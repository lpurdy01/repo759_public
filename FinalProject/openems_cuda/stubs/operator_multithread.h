/*
 * operator_multithread.h — STUB for Gate 1 local compile check only.
 *
 * Provides the minimal interface of Operator_Multithread that Engine_CUDA uses,
 * so that `nvcc -c engine_cuda.cu -I stubs/` succeeds inside the devcontainer
 * without needing the full openEMS source tree.
 *
 * The real header lives in openEMS-Project/openEMS/FDTD/operator_multithread.h.
 * Do NOT link or run any code built against these stubs — they are placeholder
 * types only. The authoritative build happens in euler_build.slurm.
 */

#pragma once

#include "arraylib_stub.h"  // ArrayLib::ArrayNIJK, FDTD_FLOAT

class Operator_Multithread
{
public:
    // Grid dimension query — used in Engine_CUDA::Init()
    virtual unsigned int GetNumberOfLines(int dir, bool includes_pml = false) const
    { return 0; }

    // Field coefficient arrays — read in Engine_CUDA::Init() to copy to GPU.
    // Layout: ArrayNIJK<FDTD_FLOAT>[component 0..2][x][y][z]
    ArrayLib::ArrayNIJK<FDTD_FLOAT>* vv_ptr = nullptr;  // volt ← volt
    ArrayLib::ArrayNIJK<FDTD_FLOAT>* vi_ptr = nullptr;  // volt ← curr
    ArrayLib::ArrayNIJK<FDTD_FLOAT>* ii_ptr = nullptr;  // curr ← curr
    ArrayLib::ArrayNIJK<FDTD_FLOAT>* iv_ptr = nullptr;  // curr ← volt

    virtual ~Operator_Multithread() = default;

protected:
    Operator_Multithread() = default;
};
