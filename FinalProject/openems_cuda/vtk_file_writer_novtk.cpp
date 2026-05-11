/*
 * vtk_file_writer_novtk.cpp — no-op stub when VTK is not available.
 * All write operations silently succeed without writing any data.
 * Compiled instead of vtk_file_writer.cpp when VTK_FOUND is false.
 */
using namespace std;
#include "vtk_file_writer.h"

VTK_File_Writer::VTK_File_Writer(std::string filename, int meshType)
{
    SetFilename(filename);
    m_MeshType = meshType;
    m_NativeDump = false;
    m_Binary = true;
    m_Compress = true;
    m_AppendMode = false;
    m_ActiveTS = false;
    m_GridData = nullptr;
}

VTK_File_Writer::~VTK_File_Writer() {}

void VTK_File_Writer::SetMeshLines(double const* const* /*lines*/, unsigned int const* /*count*/, double /*scaling*/) {}

void VTK_File_Writer::AddScalarField(std::string /*fieldname*/, double const* const* const* /*field*/) {}
void VTK_File_Writer::AddScalarField(std::string /*fieldname*/, float const* const* const* /*field*/) {}
void VTK_File_Writer::AddVectorField(std::string /*fieldname*/, double const* const* const* const* /*field*/) {}
void VTK_File_Writer::AddVectorField(std::string /*fieldname*/, float const* const* const* const* /*field*/) {}
void VTK_File_Writer::AddVectorField(std::string /*fieldname*/, ArrayLib::ArrayNIJK<float>& /*field*/) {}

int  VTK_File_Writer::GetNumberOfFields() const { return 0; }
void VTK_File_Writer::ClearAllFields() {}

bool VTK_File_Writer::Write()      { return true; }
bool VTK_File_Writer::WriteASCII() { return true; }
bool VTK_File_Writer::WriteXML()   { return true; }

std::string VTK_File_Writer::GetTimestepFilename(int /*pad_length*/) const { return m_filename; }
