/*
 * arraylib_stub.h — STUB ArrayLib types for Gate 1 local compile check only.
 *
 * Provides ArrayLib::ArrayNIJK<T> and FDTD_FLOAT so engine_cuda.cu compiles
 * against stubs/ without the full openEMS source tree.
 *
 * Real type: openEMS-Project/openEMS/FDTD/engine.h (FDTD_FLOAT)
 *            openEMS-Project/Common/arraylib.h or similar (ArrayNIJK)
 */

#pragma once

#include <cstddef>
#include <vector>

// openEMS field precision — float in standard builds
using FDTD_FLOAT = float;

namespace ArrayLib {

/*
 * ArrayNIJK<T>: 4D array indexed as [component n][x][y][z].
 * Engine_CUDA only calls GetValue / SetValue on this type.
 */
template <typename T>
class ArrayNIJK
{
public:
    ArrayNIJK() = default;
    virtual ~ArrayNIJK() = default;

    virtual T GetValue(unsigned int n, unsigned int i, unsigned int j, unsigned int k) const
    { return T{}; }

    virtual void SetValue(unsigned int n, unsigned int i, unsigned int j, unsigned int k, T val)
    {}
};

} // namespace ArrayLib
