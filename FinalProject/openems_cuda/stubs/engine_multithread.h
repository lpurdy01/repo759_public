/*
 * engine_multithread.h — STUB for Gate 1 local compile check only.
 *
 * Provides the minimal interface of Engine_Multithread that Engine_CUDA
 * inherits from and calls, so that `nvcc -c engine_cuda.cu -I stubs/`
 * succeeds inside the devcontainer without the full openEMS source tree.
 *
 * Real header: openEMS-Project/openEMS/FDTD/engine_multithread.h
 */

#pragma once

#include "operator_multithread.h"  // Operator_Multithread, FDTD_FLOAT, ArrayNIJK

class Engine_Multithread
{
public:
    static Engine_Multithread* New(const Operator_Multithread* op) { return nullptr; }

    virtual ~Engine_Multithread() = default;

    // Lifecycle
    virtual bool Init() { return true; }
    virtual void Reset() {}

    // Field update methods — Engine_CUDA overrides both of these
    virtual void UpdateVoltages(unsigned int startX, unsigned int numX) {}
    virtual void UpdateCurrents(unsigned int startX, unsigned int numX) {}

    // Number of timesteps completed
    unsigned int numTS = 0;

protected:
    Engine_Multithread() = default;

    // Pointer to the owning Operator (set by Engine_CUDA::New)
    const Operator_Multithread* Op = nullptr;

    // Host field arrays — indexed as [component n][x][y][z]
    // Engine_CUDA::UploadFields / DownloadFields read/write these.
    ArrayLib::ArrayNIJK<FDTD_FLOAT>* volt_ptr = nullptr;
    ArrayLib::ArrayNIJK<FDTD_FLOAT>* curr_ptr = nullptr;
};
