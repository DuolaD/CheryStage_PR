#include "stream_io.h"

#include <chrono>
#include <cstring>
#include <thread>

#ifdef _WIN32
#include <Saba/Base/UnicodeUtil.h>
#define NOMINMAX
#include <windows.h>
#else
#include <cerrno>
#include <signal.h>
#include <unistd.h>
#endif

namespace streamio
{
    namespace
    {
        bool g_on = false;
#ifdef _WIN32
        HANDLE g_parent = nullptr;
#else
        pid_t g_parent = 0;
        bool g_checkPpid = false;
#endif

        bool ParentExited()
        {
#ifdef _WIN32
            return g_parent && WaitForSingleObject(g_parent, 0) == WAIT_OBJECT_0;
#else
            if (!g_parent) return false;
            if (g_checkPpid && ::getppid() != g_parent) return true;
            return ::kill(g_parent, 0) == -1 && errno == ESRCH;
#endif
        }

        void Sleep1ms()
        {
#ifdef _WIN32
            Sleep(1);
#else
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
#endif
        }
    }

    std::FILE* OpenFile(const std::string& path, const char* mode)
    {
#ifdef _WIN32
        std::wstring wpath;
        saba::TryToWString(path, wpath);
        std::wstring wmode(mode, mode + std::strlen(mode));
        return _wfopen(wpath.c_str(), wmode.c_str());
#else
        return std::fopen(path.c_str(), mode);
#endif
    }

    void Enable(unsigned long parentPid)
    {
#ifdef _WIN32
        g_parent = parentPid ? OpenProcess(SYNCHRONIZE, FALSE, (DWORD)parentPid) : nullptr;
        g_on = g_parent != nullptr;   // writer already gone (or unknown): plain reads, never wait
#else
        if (!parentPid)
        {
            g_parent = 0;
            g_on = false;
            return;
        }
        pid_t pid = static_cast<pid_t>(parentPid);
        if (::kill(pid, 0) == -1 && errno == ESRCH)
        {
            g_parent = 0;
            g_on = false;
            return;
        }
        g_parent = pid;
        g_checkPpid = (::getppid() == pid);
        g_on = true;
#endif
    }

    std::size_t Read(void* dst, std::size_t size, std::size_t count, std::FILE* f)
    {
        if (!g_on) return std::fread(dst, size, count, f);
        const std::size_t want = size * count;
        std::size_t got = 0;
        char* p = static_cast<char*>(dst);
        while (got < want)
        {
            got += std::fread(p + got, 1, want - got, f);
            if (got == want || std::ferror(f)) break;
            std::clearerr(f);   // at the current end of file: wait for the writer
            if (ParentExited()) break;
            Sleep1ms();
        }
        return size ? got / size : 0;
    }
}
