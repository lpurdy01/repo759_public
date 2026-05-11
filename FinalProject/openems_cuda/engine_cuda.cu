/*
 * Engine_CUDA — optimized implementation (opt011_1)
 *
 * Probe-Gather Kernel: Selective Cell Readback
 * ─────────────────────────────────────────────
 * opt010_2 found that DMA-ing all 6 field arrays (24MB/step) costs 2.4ms —
 * worse than the original 0.6ms stream sync. The root cause is the sheer
 * volume of data, not the synchronization mechanism.
 *
 * This implementation uses a fundamentally different approach:
 *   1. **Lazy registration**: During the first PROBE_WARMUP_STEPS steps,
 *      GetVolt/GetCurr record which (n, x, y, z) cells are actually accessed
 *      by the extension code (lumped port, PML, probes, etc.).
 *   2. **Registry freeze**: After warmup, upload compact flat-index arrays
 *      (MAX_PROBE_CELLS uint32s per component) to device memory.
 *   3. **Gather kernel**: After each Yee kernel, launch a tiny 1-block kernel
 *      on m_readback_stream that reads ONLY the registered cells from m_volt[n]
 *      and writes them to m_probe_volt_d[n] (device output buffer).
 *   4. **Tiny DMA**: cudaMemcpyAsync copies the tiny probe output buffers
 *      (MAX_PROBE_CELLS * 4 bytes ≈ 512 bytes per component) to pinned host.
 *   5. **GetVolt reads from pinned shadow**: No stream sync required — just
 *      wait on the DMA completion event (already done in steady state).
 *
 * Timeline (opt011_1 steady state):
 *
 *   m_stream:          [volt_kernel_N]  [curr_kernel_N]  [volt_kernel_N+1] ...
 *   m_readback_stream:  [gather_V+DMA_N] [gather_C+DMA_N]  [gather_V+DMA_N+1] ...
 *                              ↑                ↑
 *                       ~1µs gather       ~1µs gather
 *                       ~0µs DMA          ~0µs DMA (512 bytes)
 *                       GetVolt reads     GetCurr reads
 *                       probe_volt_h      probe_curr_h
 *
 * The gather kernel + DMA complete almost instantly after the Yee kernel
 * finishes. In steady state, by the time the framework calls GetVolt for
 * step N, the gather for step N is already complete — zero waiting time.
 *
 * Expected impact:
 *   - 100³: eliminate ~1.28ms sync latency → approach kernel time (~0.59ms)
 *   - 200³: eliminate ~80ms UVM overhead → ~10ms/step (kernel time ~5ms)
 *
 * Fallback path (warm-up or new cell):
 *   - cudaStreamSynchronize(m_stream) then read from managed memory directly.
 *   - This is the safe path used during warm-up (first 8 steps).
 *
 * All prior optimizations preserved:
 *   - cudaMallocManaged + MemAdvise (GPU preferred, CPU accessed-by)
 *   - Coalesced block layout 32×4×4 (threadIdx.x → z fastest)
 *   - float2 interleaved vv/vi + ii/iv coefficient arrays (single LD.64)
 *   - Shared-memory tiling with halo cells for Yee curl stencil
 *   - m_kernel_in_flight deferred lazy sync
 *   - Cross-stream event ordering
 */

#include "engine_cuda.h"

#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <vector>
#include <time.h>

#define CUDA_CHECK(call)                                                    \
    do {                                                                    \
        cudaError_t _e = (call);                                           \
        if (_e != cudaSuccess) {                                           \
            fprintf(stderr, "CUDA error %s:%d: %s\n",                     \
                __FILE__, __LINE__, cudaGetErrorString(_e));               \
            throw std::runtime_error(cudaGetErrorString(_e));             \
        }                                                                   \
    } while (0)

// ---------------------------------------------------------------------------
// Flat index: x is slowest, z is fastest (matches openEMS layout).
// ---------------------------------------------------------------------------
__host__ __device__ __forceinline__
unsigned int idx(unsigned int x, unsigned int y, unsigned int z,
                 unsigned int ny, unsigned int nz)
{
    return x * ny * nz + y * nz + z;
}

// ---------------------------------------------------------------------------
// Block dimensions.
// threadIdx.x → z (fastest memory dim, 32 threads)
// threadIdx.y → y (middle, 4 threads)
// threadIdx.z → x (slow, 4 threads)
// Block: 32 × 4 × 4 = 512 threads
// ---------------------------------------------------------------------------
#define BZ 32
#define BY  4
#define BX  4

#define TZ (BZ + 1)
#define TY (BY + 1)
#define TX (BX + 1)

#define SMEM(lx_dim, ly_dim, lz_dim)  ((lx_dim) * TY * TZ + (ly_dim) * TZ + (lz_dim))

// ---------------------------------------------------------------------------
// Voltage kernel — reads curr, writes volt.
// Stencil uses NEGATIVE neighbours: ym1, zm1, xm1.
// ---------------------------------------------------------------------------
__global__ void kernel_update_voltages(
    float* __restrict__ vx, float* __restrict__ vy, float* __restrict__ vz,
    const float* __restrict__ cx, const float* __restrict__ cy, const float* __restrict__ cz,
    const float2* __restrict__ vvvi_x, const float2* __restrict__ vvvi_y, const float2* __restrict__ vvvi_z,
    unsigned int nx, unsigned int ny, unsigned int nz
)
{
    __shared__ float scx[TX * TY * TZ];
    __shared__ float scy[TX * TY * TZ];
    __shared__ float scz[TX * TY * TZ];

    const unsigned int gz = blockIdx.x * BZ + threadIdx.x;
    const unsigned int gy = blockIdx.y * BY + threadIdx.y;
    const unsigned int gx = blockIdx.z * BX + threadIdx.z;

    const unsigned int lz = threadIdx.x;
    const unsigned int ly = threadIdx.y;
    const unsigned int lx = threadIdx.z;

    {
        bool valid = (gx < nx && gy < ny && gz < nz);
        unsigned int gi = valid ? idx(gx, gy, gz, ny, nz) : 0u;
        scx[SMEM(lx+1, ly+1, lz+1)] = valid ? cx[gi] : 0.0f;
        scy[SMEM(lx+1, ly+1, lz+1)] = valid ? cy[gi] : 0.0f;
        scz[SMEM(lx+1, ly+1, lz+1)] = valid ? cz[gi] : 0.0f;
    }

    if (lx == 0) {
        float hcx, hcy, hcz;
        if (gx > 0 && gy < ny && gz < nz) {
            unsigned int gi = idx(gx - 1, gy, gz, ny, nz);
            hcx = cx[gi]; hcy = cy[gi]; hcz = cz[gi];
        } else {
            hcx = scx[SMEM(1, ly+1, lz+1)];
            hcy = scy[SMEM(1, ly+1, lz+1)];
            hcz = scz[SMEM(1, ly+1, lz+1)];
        }
        scx[SMEM(0, ly+1, lz+1)] = hcx;
        scy[SMEM(0, ly+1, lz+1)] = hcy;
        scz[SMEM(0, ly+1, lz+1)] = hcz;
    }

    if (ly == 0) {
        float hcx, hcy, hcz;
        if (gy > 0 && gx < nx && gz < nz) {
            unsigned int gi = idx(gx, gy - 1, gz, ny, nz);
            hcx = cx[gi]; hcy = cy[gi]; hcz = cz[gi];
        } else {
            hcx = scx[SMEM(lx+1, 1, lz+1)];
            hcy = scy[SMEM(lx+1, 1, lz+1)];
            hcz = scz[SMEM(lx+1, 1, lz+1)];
        }
        scx[SMEM(lx+1, 0, lz+1)] = hcx;
        scy[SMEM(lx+1, 0, lz+1)] = hcy;
        scz[SMEM(lx+1, 0, lz+1)] = hcz;
    }

    if (lz == 0) {
        float hcx, hcy, hcz;
        if (gz > 0 && gx < nx && gy < ny) {
            unsigned int gi = idx(gx, gy, gz - 1, ny, nz);
            hcx = cx[gi]; hcy = cy[gi]; hcz = cz[gi];
        } else {
            hcx = scx[SMEM(lx+1, ly+1, 1)];
            hcy = scy[SMEM(lx+1, ly+1, 1)];
            hcz = scz[SMEM(lx+1, ly+1, 1)];
        }
        scx[SMEM(lx+1, ly+1, 0)] = hcx;
        scy[SMEM(lx+1, ly+1, 0)] = hcy;
        scz[SMEM(lx+1, ly+1, 0)] = hcz;
    }

    __syncthreads();

    if (gx >= nx || gy >= ny || gz >= nz) return;

    unsigned int i = idx(gx, gy, gz, ny, nz);

    float s_cx      = scx[SMEM(lx+1, ly+1, lz+1)];
    float s_cy      = scy[SMEM(lx+1, ly+1, lz+1)];
    float s_cz      = scz[SMEM(lx+1, ly+1, lz+1)];
    float s_cz_xm1  = scz[SMEM(lx,   ly+1, lz+1)];
    float s_cy_xm1  = scy[SMEM(lx,   ly+1, lz+1)];
    float s_cz_ym1  = scz[SMEM(lx+1, ly,   lz+1)];
    float s_cx_ym1  = scx[SMEM(lx+1, ly,   lz+1)];
    float s_cy_zm1  = scy[SMEM(lx+1, ly+1, lz  )];
    float s_cx_zm1  = scx[SMEM(lx+1, ly+1, lz  )];

    float2 cx_coeff = vvvi_x[i];
    float2 cy_coeff = vvvi_y[i];
    float2 cz_coeff = vvvi_z[i];

    float curl_x = (s_cz - s_cz_ym1) - (s_cy - s_cy_zm1);
    vx[i] = cx_coeff.x * vx[i] + cx_coeff.y * curl_x;

    float curl_y = (s_cx - s_cx_zm1) - (s_cz - s_cz_xm1);
    vy[i] = cy_coeff.x * vy[i] + cy_coeff.y * curl_y;

    float curl_z = (s_cy - s_cy_xm1) - (s_cx - s_cx_ym1);
    vz[i] = cz_coeff.x * vz[i] + cz_coeff.y * curl_z;
}

// ---------------------------------------------------------------------------
// Current kernel — reads volt, writes curr.
// Stencil uses POSITIVE neighbours: xp1, yp1, zp1.
// ---------------------------------------------------------------------------
__global__ void kernel_update_currents(
    const float* __restrict__ vx, const float* __restrict__ vy, const float* __restrict__ vz,
    float* __restrict__ cx, float* __restrict__ cy, float* __restrict__ cz,
    const float2* __restrict__ iiiv_x, const float2* __restrict__ iiiv_y, const float2* __restrict__ iiiv_z,
    unsigned int nx, unsigned int ny, unsigned int nz
)
{
    __shared__ float svx[TX * TY * TZ];
    __shared__ float svy[TX * TY * TZ];
    __shared__ float svz[TX * TY * TZ];

    const unsigned int gz = blockIdx.x * BZ + threadIdx.x;
    const unsigned int gy = blockIdx.y * BY + threadIdx.y;
    const unsigned int gx = blockIdx.z * BX + threadIdx.z;

    const unsigned int lz = threadIdx.x;
    const unsigned int ly = threadIdx.y;
    const unsigned int lx = threadIdx.z;

    {
        bool valid = (gx < nx && gy < ny && gz < nz);
        unsigned int gi = valid ? idx(gx, gy, gz, ny, nz) : 0u;
        svx[SMEM(lx, ly, lz)] = valid ? vx[gi] : 0.0f;
        svy[SMEM(lx, ly, lz)] = valid ? vy[gi] : 0.0f;
        svz[SMEM(lx, ly, lz)] = valid ? vz[gi] : 0.0f;
    }

    if (lx == BX - 1) {
        unsigned int hx = gx + 1;
        float hvx, hvy, hvz;
        if (hx < nx && gy < ny && gz < nz) {
            unsigned int gi = idx(hx, gy, gz, ny, nz);
            hvx = vx[gi]; hvy = vy[gi]; hvz = vz[gi];
        } else {
            hvx = svx[SMEM(lx, ly, lz)];
            hvy = svy[SMEM(lx, ly, lz)];
            hvz = svz[SMEM(lx, ly, lz)];
        }
        svx[SMEM(BX, ly, lz)] = hvx;
        svy[SMEM(BX, ly, lz)] = hvy;
        svz[SMEM(BX, ly, lz)] = hvz;
    }

    if (ly == BY - 1) {
        unsigned int hy = gy + 1;
        float hvx, hvy, hvz;
        if (gx < nx && hy < ny && gz < nz) {
            unsigned int gi = idx(gx, hy, gz, ny, nz);
            hvx = vx[gi]; hvy = vy[gi]; hvz = vz[gi];
        } else {
            hvx = svx[SMEM(lx, ly, lz)];
            hvy = svy[SMEM(lx, ly, lz)];
            hvz = svz[SMEM(lx, ly, lz)];
        }
        svx[SMEM(lx, BY, lz)] = hvx;
        svy[SMEM(lx, BY, lz)] = hvy;
        svz[SMEM(lx, BY, lz)] = hvz;
    }

    if (lz == BZ - 1) {
        unsigned int hz = gz + 1;
        float hvx, hvy, hvz;
        if (gx < nx && gy < ny && hz < nz) {
            unsigned int gi = idx(gx, gy, hz, ny, nz);
            hvx = vx[gi]; hvy = vy[gi]; hvz = vz[gi];
        } else {
            hvx = svx[SMEM(lx, ly, lz)];
            hvy = svy[SMEM(lx, ly, lz)];
            hvz = svz[SMEM(lx, ly, lz)];
        }
        svx[SMEM(lx, ly, BZ)] = hvx;
        svy[SMEM(lx, ly, BZ)] = hvy;
        svz[SMEM(lx, ly, BZ)] = hvz;
    }

    __syncthreads();

    if (gx >= nx || gy >= ny || gz >= nz) return;

    unsigned int i = idx(gx, gy, gz, ny, nz);

    float s_vx      = svx[SMEM(lx,   ly,   lz  )];
    float s_vy      = svy[SMEM(lx,   ly,   lz  )];
    float s_vz      = svz[SMEM(lx,   ly,   lz  )];
    float s_vz_xp1  = svz[SMEM(lx+1, ly,   lz  )];
    float s_vy_xp1  = svy[SMEM(lx+1, ly,   lz  )];
    float s_vz_yp1  = svz[SMEM(lx,   ly+1, lz  )];
    float s_vx_yp1  = svx[SMEM(lx,   ly+1, lz  )];
    float s_vy_zp1  = svy[SMEM(lx,   ly,   lz+1)];
    float s_vx_zp1  = svx[SMEM(lx,   ly,   lz+1)];

    float2 cx_coeff = iiiv_x[i];
    float2 cy_coeff = iiiv_y[i];
    float2 cz_coeff = iiiv_z[i];

    float curl_x = (s_vz_yp1 - s_vz) - (s_vy_zp1 - s_vy);
    cx[i] = cx_coeff.x * cx[i] + cx_coeff.y * curl_x;

    float curl_y = (s_vx_zp1 - s_vx) - (s_vz_xp1 - s_vz);
    cy[i] = cy_coeff.x * cy[i] + cy_coeff.y * curl_y;

    float curl_z = (s_vy_xp1 - s_vy) - (s_vx_yp1 - s_vx);
    cz[i] = cz_coeff.x * cz[i] + cz_coeff.y * curl_z;
}

// ---------------------------------------------------------------------------
// Probe gather kernel — reads selected cells from a field array and writes
// them to a compact output buffer.
//
// One thread per registered cell slot. We pack all 3 components into one
// kernel launch (1 block, count_x + count_y + count_z threads).
//
// Parameters:
//   src_x, src_y, src_z — the three field component arrays (managed memory)
//   indices_{x,y,z}     — flat index arrays into the component arrays
//   count_{x,y,z}       — number of registered cells per component
//   out_{x,y,z}         — device output buffers
// ---------------------------------------------------------------------------
__global__ void kernel_gather_fields(
    const float* __restrict__ src_x,
    const float* __restrict__ src_y,
    const float* __restrict__ src_z,
    const uint32_t* __restrict__ indices_x,
    const uint32_t* __restrict__ indices_y,
    const uint32_t* __restrict__ indices_z,
    int count_x, int count_y, int count_z,
    float* __restrict__ out_x,
    float* __restrict__ out_y,
    float* __restrict__ out_z
)
{
    int t = (int)threadIdx.x;

    if (t < count_x) {
        out_x[t] = src_x[indices_x[t]];
        return;
    }
    t -= count_x;
    if (t < count_y) {
        out_y[t] = src_y[indices_y[t]];
        return;
    }
    t -= count_y;
    if (t < count_z) {
        out_z[t] = src_z[indices_z[t]];
    }
}

// ---------------------------------------------------------------------------
// Engine_CUDA methods
// ---------------------------------------------------------------------------

Engine_CUDA* Engine_CUDA::New(const Operator_Multithread* op)
{
    auto* eng = new Engine_CUDA(op);
    eng->Init();
    return eng;
}

Engine_CUDA::Engine_CUDA(const Operator_Multithread* op)
    : Engine_Multithread(op)
    , m_nx(0), m_ny(0), m_nz(0), m_field_elems(0)
    , m_stream(nullptr), m_readback_stream(nullptr)
    , m_device_id(0), m_gpu_ready(false)
    , m_volt_dirty_host(false), m_curr_dirty_host(false)
    , m_kernel_in_flight(false)
    , m_volt_readback_in_flight(false)
    , m_curr_readback_in_flight(false)
    , m_volt_kernel_done(nullptr), m_curr_kernel_done(nullptr)
    , m_volt_readback_done(nullptr), m_curr_readback_done(nullptr)
    , m_compute_done(nullptr)
    , m_t_volt_kernel_ms(0.0), m_t_curr_kernel_ms(0.0), m_t_gather_ms(0.0)
    , m_n_steps(0)
    , m_step_count(0)
    , m_probe_ready(false)
    , m_volt_registry_dirty(false)
    , m_curr_registry_dirty(false)
    , m_volt_probe_count(0)
    , m_curr_probe_count(0)
{
    for (int n = 0; n < 3; ++n) {
        m_volt[n] = m_curr[n] = nullptr;
        d_vvvi[n] = d_iiiv[n] = nullptr;
        m_volt_indices_d[n] = nullptr;
        m_curr_indices_d[n] = nullptr;
        m_probe_volt_d[n] = nullptr;
        m_probe_curr_d[n] = nullptr;
        m_probe_volt_h[n] = nullptr;
        m_probe_curr_h[n] = nullptr;
        m_volt_count_n[n] = 0;
        m_curr_count_n[n] = 0;
        memset(m_volt_indices_h[n], 0, sizeof(m_volt_indices_h[n]));
        memset(m_curr_indices_h[n], 0, sizeof(m_curr_indices_h[n]));
    }
    for (int i = 0; i < 4; ++i) m_events[i] = nullptr;
}

Engine_CUDA::~Engine_CUDA()
{
    Reset();
}

void Engine_CUDA::Init()
{
    Engine_Multithread::Init();

    // Override EngineType AFTER parent Init() (parent resets it to SSE).
    m_type = Engine::CUDA;

    m_nx = Op->GetNumberOfLines(0);
    m_ny = Op->GetNumberOfLines(1);
    m_nz = Op->GetNumberOfLines(2);
    m_field_elems = (size_t)m_nx * m_ny * m_nz;
    size_t bytes  = m_field_elems * sizeof(float);
    size_t bytes2 = m_field_elems * sizeof(float2);

    CUDA_CHECK(cudaGetDevice(&m_device_id));

    // Create compute stream
    CUDA_CHECK(cudaStreamCreate(&m_stream));

    // Create readback stream (gather kernel + tiny DMA, concurrent with compute)
    CUDA_CHECK(cudaStreamCreate(&m_readback_stream));

    // 4 timing events on compute stream
    for (int i = 0; i < 4; ++i)
        CUDA_CHECK(cudaEventCreate(&m_events[i]));

    // Cross-stream synchronization events (DisableTiming for lower overhead)
    CUDA_CHECK(cudaEventCreateWithFlags(&m_volt_kernel_done,    cudaEventDisableTiming));
    CUDA_CHECK(cudaEventCreateWithFlags(&m_curr_kernel_done,    cudaEventDisableTiming));
    CUDA_CHECK(cudaEventCreateWithFlags(&m_volt_readback_done,  cudaEventDisableTiming));
    CUDA_CHECK(cudaEventCreateWithFlags(&m_curr_readback_done,  cudaEventDisableTiming));
    CUDA_CHECK(cudaEventCreateWithFlags(&m_compute_done,        cudaEventDisableTiming));

    // -----------------------------------------------------------------------
    // Allocate Unified Memory for GPU-resident field arrays.
    // MemAdvise: preferred location = device, CPU has direct PCIe mapping.
    // -----------------------------------------------------------------------
    for (int n = 0; n < 3; ++n) {
        CUDA_CHECK(cudaMallocManaged(&m_volt[n], bytes));
        CUDA_CHECK(cudaMallocManaged(&m_curr[n], bytes));
        memset(m_volt[n], 0, bytes);
        memset(m_curr[n], 0, bytes);

        CUDA_CHECK(cudaMemAdvise(m_volt[n], bytes,
                                 cudaMemAdviseSetPreferredLocation, m_device_id));
        CUDA_CHECK(cudaMemAdvise(m_curr[n], bytes,
                                 cudaMemAdviseSetPreferredLocation, m_device_id));
        CUDA_CHECK(cudaMemAdvise(m_volt[n], bytes,
                                 cudaMemAdviseSetAccessedBy, cudaCpuDeviceId));
        CUDA_CHECK(cudaMemAdvise(m_curr[n], bytes,
                                 cudaMemAdviseSetAccessedBy, cudaCpuDeviceId));
    }

    // -----------------------------------------------------------------------
    // Allocate device-only operator coefficient arrays as interleaved float2.
    // -----------------------------------------------------------------------
    std::vector<float2> host_buf2(m_field_elems);

    for (int n = 0; n < 3; ++n) {
        CUDA_CHECK(cudaMalloc(&d_vvvi[n], bytes2));
        CUDA_CHECK(cudaMalloc(&d_iiiv[n], bytes2));

        for (unsigned int x = 0; x < m_nx; ++x)
            for (unsigned int y = 0; y < m_ny; ++y)
                for (unsigned int z = 0; z < m_nz; ++z) {
                    unsigned int fi = idx(x, y, z, m_ny, m_nz);
                    host_buf2[fi].x = static_cast<float>(Op->GetVV(n, x, y, z));
                    host_buf2[fi].y = static_cast<float>(Op->GetVI(n, x, y, z));
                }
        CUDA_CHECK(cudaMemcpy(d_vvvi[n], host_buf2.data(), bytes2, cudaMemcpyHostToDevice));

        for (unsigned int x = 0; x < m_nx; ++x)
            for (unsigned int y = 0; y < m_ny; ++y)
                for (unsigned int z = 0; z < m_nz; ++z) {
                    unsigned int fi = idx(x, y, z, m_ny, m_nz);
                    host_buf2[fi].x = static_cast<float>(Op->GetII(n, x, y, z));
                    host_buf2[fi].y = static_cast<float>(Op->GetIV(n, x, y, z));
                }
        CUDA_CHECK(cudaMemcpy(d_iiiv[n], host_buf2.data(), bytes2, cudaMemcpyHostToDevice));
    }

    // -----------------------------------------------------------------------
    // Allocate probe buffer resources.
    // These are tiny: MAX_PROBE_CELLS floats per component per field type.
    // -----------------------------------------------------------------------
    size_t probe_bytes = MAX_PROBE_CELLS * sizeof(float);
    size_t probe_idx_bytes = MAX_PROBE_CELLS * sizeof(uint32_t);

    for (int n = 0; n < 3; ++n) {
        // Device output buffers for gather kernels
        CUDA_CHECK(cudaMalloc(&m_probe_volt_d[n], probe_bytes));
        CUDA_CHECK(cudaMalloc(&m_probe_curr_d[n], probe_bytes));
        CUDA_CHECK(cudaMemset(m_probe_volt_d[n], 0, probe_bytes));
        CUDA_CHECK(cudaMemset(m_probe_curr_d[n], 0, probe_bytes));

        // Device index arrays (uploaded at registry freeze)
        CUDA_CHECK(cudaMalloc(&m_volt_indices_d[n], probe_idx_bytes));
        CUDA_CHECK(cudaMalloc(&m_curr_indices_d[n], probe_idx_bytes));
        CUDA_CHECK(cudaMemset(m_volt_indices_d[n], 0, probe_idx_bytes));
        CUDA_CHECK(cudaMemset(m_curr_indices_d[n], 0, probe_idx_bytes));

        // Pinned host shadow buffers (DMA target for gather output)
        CUDA_CHECK(cudaMallocHost(&m_probe_volt_h[n], probe_bytes));
        CUDA_CHECK(cudaMallocHost(&m_probe_curr_h[n], probe_bytes));
        memset(m_probe_volt_h[n], 0, probe_bytes);
        memset(m_probe_curr_h[n], 0, probe_bytes);
    }

    // Warm prefetch: migrate field arrays to GPU before first kernel.
    for (int n = 0; n < 3; ++n) {
        CUDA_CHECK(cudaMemPrefetchAsync(m_volt[n], bytes, m_device_id, m_stream));
        CUDA_CHECK(cudaMemPrefetchAsync(m_curr[n], bytes, m_device_id, m_stream));
    }
    CUDA_CHECK(cudaStreamSynchronize(m_stream));

    m_volt_dirty_host = false;
    m_curr_dirty_host = false;
    m_kernel_in_flight = false;
    m_volt_readback_in_flight = false;
    m_curr_readback_in_flight = false;
    m_step_count = 0;
    m_probe_ready = false;
    m_volt_registry_dirty = false;
    m_curr_registry_dirty = false;
    m_volt_probe_count = 0;
    m_curr_probe_count = 0;

    m_gpu_ready = true;
    fprintf(stderr,
        "[Engine_CUDA] Init OK (opt011_1 ProbeGather): "
        "grid %u x %u x %u, %.1f MB managed fields, %.1f MB device coeffs\n",
        m_nx, m_ny, m_nz,
        6.0f * bytes  / 1e6f,
        6.0f * bytes2 / 1e6f);
}

void Engine_CUDA::Reset()
{
    if (m_gpu_ready) {
        // Sync both streams before cleanup
        if (m_stream)          cudaStreamSynchronize(m_stream);
        if (m_readback_stream) cudaStreamSynchronize(m_readback_stream);

        // Collect final timing from last step if not already done
        if (m_kernel_in_flight && m_stream) {
            float ms_v = 0.0f, ms_c = 0.0f;
            cudaEventElapsedTime(&ms_v, m_events[0], m_events[1]);
            cudaEventElapsedTime(&ms_c, m_events[2], m_events[3]);
            m_t_volt_kernel_ms += ms_v;
            m_t_curr_kernel_ms += ms_c;
            m_kernel_in_flight = false;
        }
    }

    if (m_gpu_ready && m_n_steps > 0) {
        double s = (double)m_n_steps;
        fprintf(stderr,
            "[Engine_CUDA] Timing over %lu steps (ms/step avg):\n"
            "  volt kernel:    %.3f ms\n"
            "  curr kernel:    %.3f ms\n"
            "  GPU subtotal:   %.3f ms\n"
            "  probe counts:   volt=[%d,%d,%d], curr=[%d,%d,%d]\n",
            m_n_steps,
            m_t_volt_kernel_ms / s,
            m_t_curr_kernel_ms / s,
            (m_t_volt_kernel_ms + m_t_curr_kernel_ms) / s,
            m_volt_count_n[0], m_volt_count_n[1], m_volt_count_n[2],
            m_curr_count_n[0], m_curr_count_n[1], m_curr_count_n[2]
        );
    }

    for (int n = 0; n < 3; ++n) {
        if (m_volt[n])           { cudaFree(m_volt[n]);               m_volt[n]           = nullptr; }
        if (m_curr[n])           { cudaFree(m_curr[n]);               m_curr[n]           = nullptr; }
        if (d_vvvi[n])           { cudaFree(d_vvvi[n]);               d_vvvi[n]           = nullptr; }
        if (d_iiiv[n])           { cudaFree(d_iiiv[n]);               d_iiiv[n]           = nullptr; }
        if (m_probe_volt_d[n])   { cudaFree(m_probe_volt_d[n]);       m_probe_volt_d[n]   = nullptr; }
        if (m_probe_curr_d[n])   { cudaFree(m_probe_curr_d[n]);       m_probe_curr_d[n]   = nullptr; }
        if (m_volt_indices_d[n]) { cudaFree(m_volt_indices_d[n]);     m_volt_indices_d[n] = nullptr; }
        if (m_curr_indices_d[n]) { cudaFree(m_curr_indices_d[n]);     m_curr_indices_d[n] = nullptr; }
        if (m_probe_volt_h[n])   { cudaFreeHost(m_probe_volt_h[n]);   m_probe_volt_h[n]   = nullptr; }
        if (m_probe_curr_h[n])   { cudaFreeHost(m_probe_curr_h[n]);   m_probe_curr_h[n]   = nullptr; }
    }
    for (int i = 0; i < 4; ++i) {
        if (m_events[i]) { cudaEventDestroy(m_events[i]); m_events[i] = nullptr; }
    }
    if (m_volt_kernel_done)   { cudaEventDestroy(m_volt_kernel_done);   m_volt_kernel_done   = nullptr; }
    if (m_curr_kernel_done)   { cudaEventDestroy(m_curr_kernel_done);   m_curr_kernel_done   = nullptr; }
    if (m_volt_readback_done) { cudaEventDestroy(m_volt_readback_done); m_volt_readback_done = nullptr; }
    if (m_curr_readback_done) { cudaEventDestroy(m_curr_readback_done); m_curr_readback_done = nullptr; }
    if (m_compute_done)       { cudaEventDestroy(m_compute_done);       m_compute_done       = nullptr; }
    if (m_stream)          { cudaStreamDestroy(m_stream);          m_stream          = nullptr; }
    if (m_readback_stream) { cudaStreamDestroy(m_readback_stream); m_readback_stream = nullptr; }
    m_gpu_ready = false;
    Engine_Multithread::Reset();
}

// ---------------------------------------------------------------------------
// SpinWaitForEvent — use cudaEventSynchronize (blocking).
// spin-poll via cudaEventQuery caused massive overhead on this Slurm node
// (~50µs/poll, opt009_2 regression). cudaEventSynchronize sleeps the CPU
// thread and wakes when the event fires — much more efficient.
// ---------------------------------------------------------------------------
void Engine_CUDA::SpinWaitForEvent(cudaEvent_t ev) const
{
    cudaError_t e = cudaEventSynchronize(ev);
    if (e != cudaSuccess) {
        fprintf(stderr, "CUDA error in SpinWaitForEvent: %s\n",
                cudaGetErrorString(e));
        throw std::runtime_error(cudaGetErrorString(e));
    }
}

// ---------------------------------------------------------------------------
// SyncComputeIfNeeded — wait for compute stream (for SetVolt/SetCurr).
// ---------------------------------------------------------------------------
void Engine_CUDA::SyncComputeIfNeeded() const
{
    if (!m_kernel_in_flight) return;
    Engine_CUDA* self = const_cast<Engine_CUDA*>(this);

    // Only collect timing if both timing events have been recorded
    // (i.e., both volt and curr kernels have been submitted)
    SpinWaitForEvent(m_compute_done);

    float ms_v = 0.0f, ms_c = 0.0f;
    cudaEventElapsedTime(&ms_v, m_events[0], m_events[1]);
    cudaEventElapsedTime(&ms_c, m_events[2], m_events[3]);
    self->m_t_volt_kernel_ms += ms_v;
    self->m_t_curr_kernel_ms += ms_c;
    self->m_kernel_in_flight = false;
}

// ---------------------------------------------------------------------------
// SyncVoltReadback — wait for volt gather+DMA to complete (for GetVolt).
// ---------------------------------------------------------------------------
void Engine_CUDA::SyncVoltReadback() const
{
    if (!m_volt_readback_in_flight) return;
    Engine_CUDA* self = const_cast<Engine_CUDA*>(this);
    SpinWaitForEvent(m_volt_readback_done);
    self->m_volt_readback_in_flight = false;
}

// ---------------------------------------------------------------------------
// SyncCurrReadback — wait for curr gather+DMA to complete (for GetCurr).
// ---------------------------------------------------------------------------
void Engine_CUDA::SyncCurrReadback() const
{
    if (!m_curr_readback_in_flight) return;
    Engine_CUDA* self = const_cast<Engine_CUDA*>(this);
    SpinWaitForEvent(m_curr_readback_done);
    self->m_curr_readback_in_flight = false;
}

// ---------------------------------------------------------------------------
// Registry management
// ---------------------------------------------------------------------------

int Engine_CUDA::RegisterVoltCell(unsigned int n, unsigned int flat_idx)
{
    auto it = m_volt_slot_n[n].find(flat_idx);
    if (it != m_volt_slot_n[n].end()) {
        return it->second;  // already registered
    }
    if (m_volt_count_n[n] >= MAX_PROBE_CELLS) {
        return -1;  // registry full for this component
    }
    int slot = m_volt_count_n[n]++;
    m_volt_indices_h[n][slot] = flat_idx;
    m_volt_slot_n[n][flat_idx] = slot;
    m_volt_registry_dirty = true;
    return slot;
}

int Engine_CUDA::RegisterCurrCell(unsigned int n, unsigned int flat_idx)
{
    auto it = m_curr_slot_n[n].find(flat_idx);
    if (it != m_curr_slot_n[n].end()) {
        return it->second;
    }
    if (m_curr_count_n[n] >= MAX_PROBE_CELLS) {
        return -1;
    }
    int slot = m_curr_count_n[n]++;
    m_curr_indices_h[n][slot] = flat_idx;
    m_curr_slot_n[n][flat_idx] = slot;
    m_curr_registry_dirty = true;
    return slot;
}

void Engine_CUDA::FreezeVoltRegistry()
{
    size_t probe_idx_bytes = MAX_PROBE_CELLS * sizeof(uint32_t);
    for (int n = 0; n < 3; ++n) {
        if (m_volt_count_n[n] > 0) {
            CUDA_CHECK(cudaMemcpy(m_volt_indices_d[n], m_volt_indices_h[n],
                                  m_volt_count_n[n] * sizeof(uint32_t),
                                  cudaMemcpyHostToDevice));
        }
    }
    (void)probe_idx_bytes;
    m_volt_registry_dirty = false;
    fprintf(stderr, "[Engine_CUDA] Volt registry frozen: [%d, %d, %d] cells\n",
            m_volt_count_n[0], m_volt_count_n[1], m_volt_count_n[2]);
}

void Engine_CUDA::FreezeCurrRegistry()
{
    for (int n = 0; n < 3; ++n) {
        if (m_curr_count_n[n] > 0) {
            CUDA_CHECK(cudaMemcpy(m_curr_indices_d[n], m_curr_indices_h[n],
                                  m_curr_count_n[n] * sizeof(uint32_t),
                                  cudaMemcpyHostToDevice));
        }
    }
    m_curr_registry_dirty = false;
    fprintf(stderr, "[Engine_CUDA] Curr registry frozen: [%d, %d, %d] cells\n",
            m_curr_count_n[0], m_curr_count_n[1], m_curr_count_n[2]);
}

// ---------------------------------------------------------------------------
// EnqueueVoltGather — launch gather kernel + tiny DMA on m_readback_stream.
// Must be called AFTER m_volt_kernel_done is recorded on m_stream.
// ---------------------------------------------------------------------------
void Engine_CUDA::EnqueueVoltGather()
{
    int count_x = m_volt_count_n[0];
    int count_y = m_volt_count_n[1];
    int count_z = m_volt_count_n[2];
    int total = count_x + count_y + count_z;

    if (total == 0) {
        // No probe cells — record event immediately (will be complete right away)
        CUDA_CHECK(cudaEventRecord(m_volt_readback_done, m_readback_stream));
        m_volt_readback_in_flight = true;
        return;
    }

    // Make m_readback_stream wait until volt kernel completes on m_stream
    CUDA_CHECK(cudaStreamWaitEvent(m_readback_stream, m_volt_kernel_done, 0));

    // Launch gather kernel: 1 block, total threads (max 3*MAX_PROBE_CELLS=384)
    kernel_gather_fields<<<1, total, 0, m_readback_stream>>>(
        m_volt[0], m_volt[1], m_volt[2],
        m_volt_indices_d[0], m_volt_indices_d[1], m_volt_indices_d[2],
        count_x, count_y, count_z,
        m_probe_volt_d[0], m_probe_volt_d[1], m_probe_volt_d[2]
    );

    // Async DMA: gather output (tiny) device → pinned host
    if (count_x > 0)
        CUDA_CHECK(cudaMemcpyAsync(m_probe_volt_h[0], m_probe_volt_d[0],
                                   count_x * sizeof(float),
                                   cudaMemcpyDeviceToHost, m_readback_stream));
    if (count_y > 0)
        CUDA_CHECK(cudaMemcpyAsync(m_probe_volt_h[1], m_probe_volt_d[1],
                                   count_y * sizeof(float),
                                   cudaMemcpyDeviceToHost, m_readback_stream));
    if (count_z > 0)
        CUDA_CHECK(cudaMemcpyAsync(m_probe_volt_h[2], m_probe_volt_d[2],
                                   count_z * sizeof(float),
                                   cudaMemcpyDeviceToHost, m_readback_stream));

    // Record DMA completion event on readback stream
    CUDA_CHECK(cudaEventRecord(m_volt_readback_done, m_readback_stream));
    m_volt_readback_in_flight = true;
}

// ---------------------------------------------------------------------------
// EnqueueCurrGather — same as EnqueueVoltGather but for curr arrays.
// ---------------------------------------------------------------------------
void Engine_CUDA::EnqueueCurrGather()
{
    int count_x = m_curr_count_n[0];
    int count_y = m_curr_count_n[1];
    int count_z = m_curr_count_n[2];
    int total = count_x + count_y + count_z;

    if (total == 0) {
        CUDA_CHECK(cudaEventRecord(m_curr_readback_done, m_readback_stream));
        m_curr_readback_in_flight = true;
        return;
    }

    CUDA_CHECK(cudaStreamWaitEvent(m_readback_stream, m_curr_kernel_done, 0));

    kernel_gather_fields<<<1, total, 0, m_readback_stream>>>(
        m_curr[0], m_curr[1], m_curr[2],
        m_curr_indices_d[0], m_curr_indices_d[1], m_curr_indices_d[2],
        count_x, count_y, count_z,
        m_probe_curr_d[0], m_probe_curr_d[1], m_probe_curr_d[2]
    );

    if (count_x > 0)
        CUDA_CHECK(cudaMemcpyAsync(m_probe_curr_h[0], m_probe_curr_d[0],
                                   count_x * sizeof(float),
                                   cudaMemcpyDeviceToHost, m_readback_stream));
    if (count_y > 0)
        CUDA_CHECK(cudaMemcpyAsync(m_probe_curr_h[1], m_probe_curr_d[1],
                                   count_y * sizeof(float),
                                   cudaMemcpyDeviceToHost, m_readback_stream));
    if (count_z > 0)
        CUDA_CHECK(cudaMemcpyAsync(m_probe_curr_h[2], m_probe_curr_d[2],
                                   count_z * sizeof(float),
                                   cudaMemcpyDeviceToHost, m_readback_stream));

    CUDA_CHECK(cudaEventRecord(m_curr_readback_done, m_readback_stream));
    m_curr_readback_in_flight = true;
}

// ---------------------------------------------------------------------------
// Prefetch helpers (edge cases — when extensions dirty the buffers via Set*)
// ---------------------------------------------------------------------------
void Engine_CUDA::PrefetchVoltToDevice()
{
    SyncComputeIfNeeded();
    if (m_volt_readback_in_flight) {
        cudaStreamSynchronize(m_readback_stream);
        m_volt_readback_in_flight = false;
    }
    size_t bytes = m_field_elems * sizeof(float);
    for (int n = 0; n < 3; ++n)
        CUDA_CHECK(cudaMemPrefetchAsync(m_volt[n], bytes, m_device_id, m_stream));
    m_volt_dirty_host = false;
}

void Engine_CUDA::PrefetchCurrToDevice()
{
    SyncComputeIfNeeded();
    if (m_curr_readback_in_flight) {
        cudaStreamSynchronize(m_readback_stream);
        m_curr_readback_in_flight = false;
    }
    size_t bytes = m_field_elems * sizeof(float);
    for (int n = 0; n < 3; ++n)
        CUDA_CHECK(cudaMemPrefetchAsync(m_curr[n], bytes, m_device_id, m_stream));
    m_curr_dirty_host = false;
}

// ---------------------------------------------------------------------------
// Slow path: sync compute stream, read from managed memory directly.
// Used during warm-up and for cells not in the registry.
//
// NOTE: During warm-up, the curr timing events may not have been recorded yet
// (if GetVolt is called between UpdateVoltages and UpdateCurrents).
// We use cudaStreamSynchronize(m_stream) rather than event timing to avoid
// calling cudaEventElapsedTime on unrecorded events.
// ---------------------------------------------------------------------------
FDTD_FLOAT Engine_CUDA::GetVoltSlow(unsigned int n, unsigned int x,
                                     unsigned int y, unsigned int z) const
{
    if (m_kernel_in_flight) {
        // Use stream sync (safe even if only volt kernel has been submitted)
        cudaStreamSynchronize(m_stream);
        // Don't update timing here — leave m_kernel_in_flight set.
        // SyncComputeIfNeeded() will handle timing collection.
        // Actually we must clear the flag to avoid double-sync.
        // But timing collection requires BOTH events to be recorded.
        // Solution: just sync stream, leave timing for end of step.
        Engine_CUDA* self = const_cast<Engine_CUDA*>(this);
        self->m_kernel_in_flight = false;
    }
    return static_cast<FDTD_FLOAT>(m_volt[n][idx(x, y, z, m_ny, m_nz)]);
}

FDTD_FLOAT Engine_CUDA::GetCurrSlow(unsigned int n, unsigned int x,
                                     unsigned int y, unsigned int z) const
{
    if (m_kernel_in_flight) {
        cudaStreamSynchronize(m_stream);
        Engine_CUDA* self = const_cast<Engine_CUDA*>(this);
        self->m_kernel_in_flight = false;
    }
    return static_cast<FDTD_FLOAT>(m_curr[n][idx(x, y, z, m_ny, m_nz)]);
}

// ---------------------------------------------------------------------------
// Field accessors
// ---------------------------------------------------------------------------

FDTD_FLOAT Engine_CUDA::GetVolt(unsigned int n, unsigned int x,
                                 unsigned int y, unsigned int z) const
{
    Engine_CUDA* self = const_cast<Engine_CUDA*>(this);
    unsigned int flat = idx(x, y, z, m_ny, m_nz);

    if (!m_probe_ready) {
        // Warm-up path: register this cell, then fall back to slow read
        self->RegisterVoltCell(n, flat);
        return GetVoltSlow(n, x, y, z);
    }

    // Fast path: check if cell is in registry
    auto it = m_volt_slot_n[n].find(flat);
    if (it == m_volt_slot_n[n].end()) {
        // Cell not in registry — appeared after warmup freeze.
        // Register it and force a re-freeze on next UpdateVoltages,
        // but use slow path for this call.
        self->RegisterVoltCell(n, flat);
        // Re-freeze will happen in next UpdateVoltages because m_volt_registry_dirty
        return GetVoltSlow(n, x, y, z);
    }

    // Cell is registered — wait for gather+DMA readback, then read shadow
    SyncVoltReadback();
    return static_cast<FDTD_FLOAT>(m_probe_volt_h[n][it->second]);
}

void Engine_CUDA::SetVolt(unsigned int n, unsigned int x,
                           unsigned int y, unsigned int z, FDTD_FLOAT value)
{
    // Must sync BOTH streams before CPU writes to managed memory.
    SyncComputeIfNeeded();
    if (m_volt_readback_in_flight) {
        cudaStreamSynchronize(m_readback_stream);
        m_volt_readback_in_flight = false;
    }
    unsigned int fi = idx(x, y, z, m_ny, m_nz);
    m_volt[n][fi] = static_cast<float>(value);
    // Also update probe shadow if cell is registered (keeps shadow consistent)
    Engine_CUDA* self = const_cast<Engine_CUDA*>(this);
    auto it = m_volt_slot_n[n].find(fi);
    if (it != m_volt_slot_n[n].end()) {
        self->m_probe_volt_h[n][it->second] = static_cast<float>(value);
    }
    m_volt_dirty_host = true;
}

FDTD_FLOAT Engine_CUDA::GetCurr(unsigned int n, unsigned int x,
                                 unsigned int y, unsigned int z) const
{
    Engine_CUDA* self = const_cast<Engine_CUDA*>(this);
    unsigned int flat = idx(x, y, z, m_ny, m_nz);

    if (!m_probe_ready) {
        self->RegisterCurrCell(n, flat);
        return GetCurrSlow(n, x, y, z);
    }

    auto it = m_curr_slot_n[n].find(flat);
    if (it == m_curr_slot_n[n].end()) {
        self->RegisterCurrCell(n, flat);
        return GetCurrSlow(n, x, y, z);
    }

    SyncCurrReadback();
    return static_cast<FDTD_FLOAT>(m_probe_curr_h[n][it->second]);
}

void Engine_CUDA::SetCurr(unsigned int n, unsigned int x,
                           unsigned int y, unsigned int z, FDTD_FLOAT value)
{
    SyncComputeIfNeeded();
    if (m_curr_readback_in_flight) {
        cudaStreamSynchronize(m_readback_stream);
        m_curr_readback_in_flight = false;
    }
    unsigned int fi = idx(x, y, z, m_ny, m_nz);
    m_curr[n][fi] = static_cast<float>(value);
    Engine_CUDA* self = const_cast<Engine_CUDA*>(this);
    auto it = m_curr_slot_n[n].find(fi);
    if (it != m_curr_slot_n[n].end()) {
        self->m_probe_curr_h[n][it->second] = static_cast<float>(value);
    }
    m_curr_dirty_host = true;
}

// ---------------------------------------------------------------------------
// UpdateVoltages
//
// Sequence:
//   1. Registry: freeze if warm-up complete or re-freeze if dirty
//   2. Prefetch if dirty from CPU writes
//   3. Launch volt kernel (async on m_stream)
//   4. Record timing events + volt_kernel_done
//   5. Enqueue volt gather + tiny DMA (fast path, after warmup)
// ---------------------------------------------------------------------------
void Engine_CUDA::UpdateVoltages(unsigned int startX, unsigned int numX)
{
    if (startX != 0) return;

    if (!m_gpu_ready) {
        Engine_Multithread::UpdateVoltages(startX, numX);
        return;
    }

    // Handle registry state transitions on UpdateVoltages
    if (!m_probe_ready && m_step_count >= PROBE_WARMUP_STEPS) {
        // Warm-up done — freeze both registries and activate fast path
        if (m_volt_registry_dirty) FreezeVoltRegistry();
        if (m_curr_registry_dirty) FreezeCurrRegistry();
        m_probe_ready = true;
        fprintf(stderr, "[Engine_CUDA] Probe fast path activated at step %d\n",
                m_step_count);
    } else if (m_probe_ready && m_volt_registry_dirty) {
        // New cells appeared after freeze — re-freeze
        FreezeVoltRegistry();
    }

    if (m_volt_dirty_host) PrefetchVoltToDevice();
    if (m_curr_dirty_host) PrefetchCurrToDevice();

    dim3 block(BZ, BY, BX);
    dim3 grid(
        (m_nz + BZ - 1) / BZ,
        (m_ny + BY - 1) / BY,
        (m_nx + BX - 1) / BX
    );

    // Timing: volt_start
    CUDA_CHECK(cudaEventRecord(m_events[0], m_stream));

    kernel_update_voltages<<<grid, block, 0, m_stream>>>(
        m_volt[0], m_volt[1], m_volt[2],
        m_curr[0], m_curr[1], m_curr[2],
        d_vvvi[0], d_vvvi[1], d_vvvi[2],
        m_nx, m_ny, m_nz
    );

    // Timing: volt_stop
    CUDA_CHECK(cudaEventRecord(m_events[1], m_stream));

    // Cross-stream sync event: readback stream waits on this before gather
    CUDA_CHECK(cudaEventRecord(m_volt_kernel_done, m_stream));

    // Enqueue volt gather (fast path) after warmup
    if (m_probe_ready) {
        EnqueueVoltGather();
    }

    m_kernel_in_flight = true;
    m_volt_dirty_host = false;
}

// ---------------------------------------------------------------------------
// UpdateCurrents
//
// Sequence:
//   1. Re-freeze curr registry if dirty (post-warmup)
//   2. Prefetch if dirty
//   3. Launch curr kernel (async on m_stream, after volt kernel due to FIFO)
//   4. Record timing + curr_kernel_done + compute_done
//   5. Enqueue curr gather + tiny DMA (fast path, after warmup)
//   6. Increment step counter (warm-up tracking)
// ---------------------------------------------------------------------------
void Engine_CUDA::UpdateCurrents(unsigned int startX, unsigned int numX)
{
    if (startX != 0) return;

    if (!m_gpu_ready) {
        Engine_Multithread::UpdateCurrents(startX, numX);
        return;
    }

    // Handle curr registry re-freeze if needed
    if (m_probe_ready && m_curr_registry_dirty) {
        FreezeCurrRegistry();
    }

    if (m_volt_dirty_host) PrefetchVoltToDevice();
    if (m_curr_dirty_host) PrefetchCurrToDevice();

    dim3 block(BZ, BY, BX);
    dim3 grid(
        (m_nz + BZ - 1) / BZ,
        (m_ny + BY - 1) / BY,
        (m_nx + BX - 1) / BX
    );

    // Timing: curr_start
    CUDA_CHECK(cudaEventRecord(m_events[2], m_stream));

    kernel_update_currents<<<grid, block, 0, m_stream>>>(
        m_volt[0], m_volt[1], m_volt[2],
        m_curr[0], m_curr[1], m_curr[2],
        d_iiiv[0], d_iiiv[1], d_iiiv[2],
        m_nx, m_ny, m_nz
    );

    // Timing: curr_stop
    CUDA_CHECK(cudaEventRecord(m_events[3], m_stream));

    // Cross-stream sync: readback stream waits on this before curr gather
    CUDA_CHECK(cudaEventRecord(m_curr_kernel_done, m_stream));

    // Compute-done sentinel for SyncComputeIfNeeded()
    CUDA_CHECK(cudaEventRecord(m_compute_done, m_stream));

    // Enqueue curr gather (fast path) after warmup
    if (m_probe_ready) {
        EnqueueCurrGather();
    }

    m_kernel_in_flight = true;
    m_curr_dirty_host = false;

    // Increment step counter (tracks warm-up window)
    ++m_step_count;
    ++m_n_steps;
}
