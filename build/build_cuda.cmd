@echo off
rem CUDA build of llama-server and llama-bench for one GPU arch (default 86 = RTX 30-series), MSVC + Ninja.
rem Usage: build_cuda.cmd <llama.cpp source dir> <build dir> [cuda arch]
rem Needs VS 2022 Build Tools (C++), CMake, Ninja and the CUDA toolkit (tested with 13.5) on PATH or CUDA_PATH.
rem After the build, copy cudart64_13.dll, cublas64_13.dll and cublasLt64_13.dll next to the .exe files.
setlocal
if "%~2"=="" (echo usage: %~nx0 ^<src^> ^<build^> [arch] & exit /b 1)
set "ARCH=%~3"
if "%ARCH%"=="" set "ARCH=86"
for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set VSDIR=%%i
if "%VSDIR%"=="" (echo no MSVC found & exit /b 2)
call "%VSDIR%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 3
cmake -S "%~1" -B "%~2" -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=%ARCH% ^
  -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF || exit /b 4
cmake --build "%~2" --target llama-server llama-bench || exit /b 5
echo BUILD OK
