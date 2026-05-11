/*
 * Engine_CUDA — CUDA-accelerated FDTD engine for openEMS (opt011_1)
 *
 * Key change from opt010_2:
 *   Probe-gather kernel: instead of copying ALL field arrays to host (24MB/step
 *   = 2.4ms PCIe), we launch a tiny CUDA gather kernel that extracts only the
 *   cells accessed by GetVolt/GetCurr (~8-64 floats), then DMA just that
 *   tiny buffer to pinned host memory (~0ns PCIe cost).
 *
 * Architecture:
 *   1. Lazy probe cell registration:
 *      - First few calls to GetVolt/GetCurr (warm-up window) record which
 *        (n, flat_idx) cells are actually accessed by the extensions.
 *      - After PROBE_WARMUP_STEPS steps, the registry is frozen and uploaded
 *        to device as compact index arrays.
 *      - From then on: instead of syncing the full compute stream, we launch
 *        a tiny gather kernel on m_readback_stream that reads only the registered
 *        cells and writes them to m_probe_volt_d / m_probe_curr_d (device).
 *      - A 64-byte cudaMemcpyAsync DMA copies those values to pinned host.
 *      - GetVolt reads from the pinned shadow (m_probe_volt_h[n][slot]).
 *
 *   2. Fast path (after warm-up):
 *      - After volt kernel: record m_volt_kernel_done event on m_stream.
 *        Launch gather kernel on m_readback_stream (stream waits on event).
 *        Record m_volt_readback_done on m_readback_stream.
 *      - GetVolt: cudaEventSynchronize(m_volt_readback_done), read shadow.
 *        For cells not in registry (new cell after freeze): fallback sync.
 *
 *   3. Fallback path (warm-up or new cell):
 *      - cudaStreamSynchronize(m_stream) then read managed memory directly.
 *        This is the safe, always-correct path.
 *
 *   4. SetVolt/SetCurr: sync both streams, write managed memory + shadow,
 *      prefetch to device. Registry must be rebuilt if warmup not done.
 *
 * All prior optimizations preserved:
 *   - cudaMallocManaged + MemAdvise (GPU preferred, CPU accessed-by)
 *   - Coalesced block layout 32×4×4 (threadIdx.x → z fastest dim)
 *   - float2 interleaved vv/vi + ii/iv coefficient arrays
 *   - Shared-memory tiling with halo cells
 *   - m_kernel_in_flight deferred lazy sync
 *
 * No mutable members — nvcc + GCC13 trigger template errors in basic_string.h
 * for any header-declared mutable field. Use const_cast in .cu implementations.
 */

#pragma once

#include "engine_multithread.h"
#include "operator_multithread.h"

#include <cuda_runtime.h>
#include <unordered_map>
#include <vector>
#include <cstdint>

// Maximum number of distinct probe cells per field component (volt or curr).
// If more cells are accessed, extra cells fall back to the slow sync path.
static const int MAX_PROBE_CELLS = 128;

// Warm-up window: number of steps during which GetVolt/GetCurr are allowed
// to fall back to the slow path while building the probe registry.
// After this many steps, the registry is frozen and the fast path activates.
static const int PROBE_WARMUP_STEPS = 8;

class Engine_CUDA : public Engine_Multithread
{
public:
    static Engine_CUDA* New(const Operator_Multithread* op);
    virtual ~Engine_CUDA();

    virtual void Init() override;
    virtual void Reset() override;

    virtual void UpdateVoltages(unsigned int startX, unsigned int numX) override;
    virtual void UpdateCurrents(unsigned int startX, unsigned int numX) override;

    virtual FDTD_FLOAT GetVolt(unsigned int n, unsigned int x, unsigned int y, unsigned int z) const override;
    virtual void       SetVolt(unsigned int n, unsigned int x, unsigned int y, unsigned int z, FDTD_FLOAT value) override;
    virtual FDTD_FLOAT GetCurr(unsigned int n, unsigned int x, unsigned int y, unsigned int z) const override;
    virtual void       SetCurr(unsigned int n, unsigned int x, unsigned int y, unsigned int z, FDTD_FLOAT value) override;

    // pos[3] overloads — delegate to 4-arg versions
    virtual FDTD_FLOAT GetVolt(unsigned int n, const unsigned int pos[3]) const override { return GetVolt(n, pos[0], pos[1], pos[2]); }
    virtual void       SetVolt(unsigned int n, const unsigned int pos[3], FDTD_FLOAT value) override { SetVolt(n, pos[0], pos[1], pos[2], value); }
    virtual FDTD_FLOAT GetCurr(unsigned int n, const unsigned int pos[3]) const override { return GetCurr(n, pos[0], pos[1], pos[2]); }
    virtual void       SetCurr(unsigned int n, const unsigned int pos[3], FDTD_FLOAT value) override { SetCurr(n, pos[0], pos[1], pos[2], value); }

protected:
    Engine_CUDA(const Operator_Multithread* op);

    unsigned int m_nx, m_ny, m_nz;
    size_t       m_field_elems;

    // Unified Memory field arrays (GPU-resident working buffers)
    float* m_volt[3];   // cudaMallocManaged — GPU home
    float* m_curr[3];   // cudaMallocManaged — GPU home

    // Device-only operator coefficient arrays — interleaved float2 pairs.
    // d_vvvi[n][i] = {vv, vi}  — used by voltage kernel
    // d_iiiv[n][i] = {ii, iv}  — used by current kernel
    float2* d_vvvi[3];
    float2* d_iiiv[3];

    // Compute stream — Yee kernels run here
    cudaStream_t m_stream;

    // Readback stream — gather kernel + tiny DMA run here
    cudaStream_t m_readback_stream;

    // 4 timing events: [0]=volt_start, [1]=volt_stop, [2]=curr_start, [3]=curr_stop
    cudaEvent_t  m_events[4];

    // Cross-stream synchronization events (DisableTiming for low overhead):
    //   m_volt_kernel_done — recorded on m_stream after volt kernel finishes
    //   m_curr_kernel_done — recorded on m_stream after curr kernel finishes
    // The readback stream waits on these before starting gather kernels.
    cudaEvent_t  m_volt_kernel_done;
    cudaEvent_t  m_curr_kernel_done;

    // Readback completion events — recorded on m_readback_stream after gather+DMA:
    //   m_volt_readback_done — probe volt shadow is valid after this
    //   m_curr_readback_done — probe curr shadow is valid after this
    // GetVolt/GetCurr block on these.
    cudaEvent_t  m_volt_readback_done;
    cudaEvent_t  m_curr_readback_done;

    // Sentinel for compute stream — recorded after curr kernel.
    // SyncComputeIfNeeded() polls this for SetVolt/SetCurr.
    cudaEvent_t  m_compute_done;

    int  m_device_id;
    bool m_gpu_ready;
    bool m_volt_dirty_host;
    bool m_curr_dirty_host;
    bool m_kernel_in_flight;          // compute kernels in m_stream
    bool m_volt_readback_in_flight;   // volt gather+DMA in m_readback_stream
    bool m_curr_readback_in_flight;   // curr gather+DMA in m_readback_stream

    // Accumulated timing (ms), printed in Reset()
    double m_t_volt_kernel_ms;
    double m_t_curr_kernel_ms;
    double m_t_gather_ms;   // total time in gather kernels + DMA
    unsigned long m_n_steps;

    // -----------------------------------------------------------------------
    // Probe registry — lazy cell registration for GetVolt/GetCurr fast path
    // -----------------------------------------------------------------------

    // Step counter — used to track warm-up window
    int m_step_count;

    // Whether the probe fast path is active (registry frozen + uploaded)
    bool m_probe_ready;

    // Host-side registry: maps flat_index → slot_index, per component
    // Key: (n * m_field_elems + flat_idx),  Value: slot
    // Using unordered_map<uint64_t, int> — only accessed during warm-up
    std::unordered_map<uint64_t, int> m_volt_registry;  // volt probe registry
    std::unordered_map<uint64_t, int> m_curr_registry;  // curr probe registry

    // Whether registry has new entries since last upload
    bool m_volt_registry_dirty;
    bool m_curr_registry_dirty;

    // Host-side flat index lists (parallel arrays, indexed by slot)
    // m_volt_indices_h[n][slot] = flat_index into m_volt[n]
    uint32_t m_volt_indices_h[3][MAX_PROBE_CELLS];
    uint32_t m_curr_indices_h[3][MAX_PROBE_CELLS];
    int m_volt_probe_count;   // total registered volt cells (across all n)
    int m_curr_probe_count;   // total registered curr cells (across all n)

    // Per-component slot counts (subset of total)
    int m_volt_count_n[3];   // how many slots registered for component n
    int m_curr_count_n[3];   // how many slots registered for component n

    // Per-component slot lookups: (n, flat_idx) -> slot
    // slot is index into m_probe_volt_h[n][slot]
    std::unordered_map<uint64_t, int> m_volt_slot_n[3];  // per-component lookup
    std::unordered_map<uint64_t, int> m_curr_slot_n[3];  // per-component lookup

    // Device index arrays (uploaded once at registry freeze):
    // m_volt_indices_d[n][slot] = flat_index into m_volt[n]
    uint32_t* m_volt_indices_d[3];  // device, MAX_PROBE_CELLS each
    uint32_t* m_curr_indices_d[3];  // device, MAX_PROBE_CELLS each

    // Device output buffers for gather kernel:
    // m_probe_volt_d[n][slot] = gathered voltage value
    float* m_probe_volt_d[3];   // device, MAX_PROBE_CELLS each
    float* m_probe_curr_d[3];   // device, MAX_PROBE_CELLS each

    // Pinned host shadow — DMA target (tiny, just MAX_PROBE_CELLS floats per component)
    float* m_probe_volt_h[3];   // cudaMallocHost, MAX_PROBE_CELLS each
    float* m_probe_curr_h[3];   // cudaMallocHost, MAX_PROBE_CELLS each

    // -----------------------------------------------------------------------
    // Internal methods
    // -----------------------------------------------------------------------

    // Spin-wait helpers
    void SpinWaitForEvent(cudaEvent_t ev) const;

    // Sync compute stream (for SetVolt/SetCurr before CPU writes)
    void SyncComputeIfNeeded() const;

    // Sync volt/curr probe readback (for GetVolt/GetCurr fast path)
    void SyncVoltReadback() const;
    void SyncCurrReadback() const;

    // Enqueue gather kernel + tiny DMA on m_readback_stream
    void EnqueueVoltGather();
    void EnqueueCurrGather();

    // Prefetch field arrays to/from device (edge cases after Set*)
    void PrefetchVoltToDevice();
    void PrefetchCurrToDevice();

    // Registry management
    void FreezeVoltRegistry();   // upload volt index array, set m_probe_ready
    void FreezeCurrRegistry();   // upload curr index array

    // Register a volt/curr cell (called during warm-up from GetVolt/GetCurr)
    // Returns slot index, or -1 if registry full
    int RegisterVoltCell(unsigned int n, unsigned int flat_idx);
    int RegisterCurrCell(unsigned int n, unsigned int flat_idx);

    // Fallback slow path: sync compute stream, return from managed memory
    FDTD_FLOAT GetVoltSlow(unsigned int n, unsigned int x, unsigned int y, unsigned int z) const;
    FDTD_FLOAT GetCurrSlow(unsigned int n, unsigned int x, unsigned int y, unsigned int z) const;
};
