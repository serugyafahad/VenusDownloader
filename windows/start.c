#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>
static WCHAR base[32768],path[32768],cmd[32768],msg[32768];
static int error(const WCHAR *what, DWORD code){
 WCHAR reason[512]={0};
 FormatMessageW(FORMAT_MESSAGE_FROM_SYSTEM|FORMAT_MESSAGE_IGNORE_INSERTS,NULL,code,0,reason,512,NULL);
 swprintf(msg,32768,L"%ls\n%.16000ls\n\nWindows error %lu: %ls\nReinstall Venus from the complete installer. If Windows blocked a file, review Protection History. Keep protection enabled.",what,path,code,reason);
 WCHAR data[2048];
 DWORD n=GetEnvironmentVariableW(L"LOCALAPPDATA",data,1950);
 if(n&&n<1950){wcscat(data,L"\\Venus");CreateDirectoryW(data,NULL);wcscat(data,L"\\launcher.log");HANDLE f=CreateFileW(data,GENERIC_WRITE,FILE_SHARE_READ,NULL,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL,NULL);if(f!=INVALID_HANDLE_VALUE){DWORD done;WriteFile(f,msg,wcslen(msg)*sizeof(WCHAR),&done,NULL);CloseHandle(f);}}
 MessageBoxW(NULL,msg,L"Venus startup",MB_ICONERROR);return 1;
}
int WINAPI WinMain(HINSTANCE a,HINSTANCE b,LPSTR c,int d){
 DWORD n=GetModuleFileNameW(NULL,base,32768);
 if(!n||n>15000)return error(L"Cannot resolve the program folder",ERROR_FILENAME_EXCED_RANGE);
 *wcsrchr(base,L'\\')=0;
 const WCHAR *parts[]={L"app.py",L"runtime\\python313.dll",L"runtime\\PySide6\\plugins\\platforms\\qwindows.dll",L"runtime\\pythonw.exe"};
 for(int i=0;i<4;i++){
 swprintf(path,32768,L"%ls\\%ls",base,parts[i]);
 HANDLE f=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,NULL);
 if(f==INVALID_HANDLE_VALUE)return error(L"Cannot read a required Venus file",GetLastError());
 WORD mz=0;DWORD done=0;ReadFile(f,&mz,2,&done,NULL);CloseHandle(f);
 if(done!=2||(i&&mz!=0x5a4d))return error(L"A required file is damaged",ERROR_BAD_EXE_FORMAT);
 }
 swprintf(cmd,32768,L"\"%ls\" -I \"%ls\\app.py\"",path,base);
 STARTUPINFOW si={sizeof(si)};PROCESS_INFORMATION pi={0};
 if(!CreateProcessW(path,cmd,NULL,NULL,FALSE,0,NULL,base,&si,&pi))return error(L"Windows could not start Venus",GetLastError());
 CloseHandle(pi.hThread);WaitForSingleObject(pi.hProcess,INFINITE);
 DWORD code=0;GetExitCodeProcess(pi.hProcess,&code);CloseHandle(pi.hProcess);
 if(code)return error(L"Venus stopped during execution. See %LOCALAPPDATA%\\Venus\\startup.log",code);
 return 0;
}
