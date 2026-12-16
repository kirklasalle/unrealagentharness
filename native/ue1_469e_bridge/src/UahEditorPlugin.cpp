/*
 * OldUnreal 469e In-Process Editor Bridge Plugin (`UahEditorBridge.dll`)
 *
 * When compiled with `-DOLDUNREAL_SDK_DIR=<path-to-469e-sdk>`, links against
 * Core.lib / Engine.lib / Editor.lib to provide:
 *   - Synchronous `GEditor->Exec(...)` with captured `FOutputDevice` responses
 *   - Live `ULevel::Actors` traversal (`query_actors`)
 *   - Native collision queries (`SinglePointCheck` / `SingleLineCheck`) for PlayerStart fit
 *
 * Socket I/O runs on a background Winsock2 thread bound strictly to 127.0.0.1,
 * marshaling all `GEditor` / `ULevel` calls onto the UnrealEd main thread via
 * `uah::MainThreadDispatcher` + `UahBridge_PumpMainThread()`.
 */

#include "UahBridgeProtocol.h"
#include "UahBridgeServer.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#endif

#include <memory>
#include <sstream>
#include <string>
#include <vector>

#ifdef UAH_WITH_OLDUNREAL_SDK
#include "Engine.h"
#include "Editor.h"

class FUahOutputCapture : public FOutputDevice {
public:
    std::string Buffer;
    void Serialize(const TCHAR* Data, EName Event) override {
        if (Data) {
            Buffer += TCHAR_TO_ANSI(Data);
            Buffer += "\n";
        }
    }
};

static uah::MainThreadDispatcher g_dispatcher;
static std::unique_ptr<uah::UahBridgeServer> g_bridge_server;
static HWND g_pump_hwnd = nullptr;
static WNDPROC g_orig_wndproc = nullptr;
static constexpr UINT UAH_WM_PUMP = WM_APP + 0x41;

static std::string HandleEditorRpcOnMainThread(const std::string& method, const std::string& raw_request) {
    if (!GEditor) {
        return "{\"ok\":false,\"error\":\"GEditor is null\"}";
    }
    if (method == uah::kMethodExec) {
        std::string cmd = uah::ExtractJsonField(raw_request, "command");
        FUahOutputCapture cap;
        UBOOL ok = GEditor->Exec(ANSI_TO_TCHAR(cmd.c_str()), cap);
        return std::string("{\"ok\":") + (ok ? "true" : "false") +
               ",\"output\":\"" + uah::EscapeJsonString(cap.Buffer) + "\"}";
    }
    if (method == uah::kMethodQueryActors && GEditor->Level) {
        std::string class_filter = uah::ExtractJsonField(raw_request, "class");
        std::ostringstream os;
        os << "{\"ok\":true,\"actors\":[";
        UBOOL first = 1;
        for (INT i = 0; i < GEditor->Level->Actors.Num(); ++i) {
            AActor* Actor = GEditor->Level->Actors(i);
            if (!Actor) continue;
            std::string cls_name = TCHAR_TO_ANSI(Actor->GetClass()->GetName());
            if (!class_filter.empty() && cls_name.find(class_filter) == std::string::npos) {
                continue;
            }
            if (!first) os << ",";
            first = 0;
            os << "{\"name\":\"" << uah::EscapeJsonString(TCHAR_TO_ANSI(Actor->GetName())) << "\""
               << ",\"class\":\"" << uah::EscapeJsonString(cls_name) << "\""
               << ",\"location\":[" << Actor->Location.X << "," << Actor->Location.Y << "," << Actor->Location.Z << "]}";
        }
        os << "]}";
        return os.str();
    }
    if (method == uah::kMethodPointCheck && GEditor->Level) {
        std::vector<float> loc_vals;
        std::vector<float> ext_vals;
        uah::ExtractJsonFloatArray(raw_request, "location", loc_vals, 3);
        uah::ExtractJsonFloatArray(raw_request, "extent", ext_vals, 3);

        FVector Loc(
            loc_vals.size() >= 3 ? loc_vals[0] : 0.0f,
            loc_vals.size() >= 3 ? loc_vals[1] : 0.0f,
            loc_vals.size() >= 3 ? loc_vals[2] : 0.0f
        );
        FVector Ext(
            ext_vals.size() >= 3 ? ext_vals[0] : 17.0f,
            ext_vals.size() >= 3 ? ext_vals[1] : 17.0f,
            ext_vals.size() >= 3 ? ext_vals[2] : 39.0f
        );
        FCheckResult Hit(1.0f);
        UBOOL clear = GEditor->Level->SinglePointCheck(Hit, Loc, Ext, 0, nullptr, 1);
        return std::string("{\"ok\":true,\"clear\":") + (clear ? "true" : "false") + "}";
    }
    if (method == uah::kMethodLineCheck && GEditor->Level) {
        std::vector<float> start_vals;
        std::vector<float> end_vals;
        std::vector<float> ext_vals;
        if (!uah::ExtractJsonFloatArray(raw_request, "start", start_vals, 3) ||
            !uah::ExtractJsonFloatArray(raw_request, "end", end_vals, 3)) {
            return "{\"ok\":false,\"error\":\"line_check requires start and end [x,y,z] arrays\"}";
        }
        uah::ExtractJsonFloatArray(raw_request, "extent", ext_vals, 3);
        FVector Start(start_vals[0], start_vals[1], start_vals[2]);
        FVector End(end_vals[0], end_vals[1], end_vals[2]);
        FVector Ext(
            ext_vals.size() >= 3 ? ext_vals[0] : 0.0f,
            ext_vals.size() >= 3 ? ext_vals[1] : 0.0f,
            ext_vals.size() >= 3 ? ext_vals[2] : 0.0f
        );
        FCheckResult Hit(1.0f);
        UBOOL clear = GEditor->Level->SingleLineCheck(Hit, nullptr, End, Start, TRACE_AllColliding, Ext);
        std::ostringstream os;
        os << "{\"ok\":true,\"clear\":" << (clear ? "true" : "false")
           << ",\"time\":" << Hit.Time
           << ",\"hit_location\":[" << Hit.Location.X << "," << Hit.Location.Y << "," << Hit.Location.Z << "]}";
        return os.str();
    }
    if (method == uah::kMethodGetViewportFrame) {
        INT sx = (GEditor->Client && GEditor->Client->Viewports.Num() > 0) ? GEditor->Client->Viewports(0)->SizeX : 0;
        INT sy = (GEditor->Client && GEditor->Client->Viewports.Num() > 0) ? GEditor->Client->Viewports(0)->SizeY : 0;
        std::ostringstream os;
        os << "{\"ok\":true,\"width\":" << sx << ",\"height\":" << sy
           << ",\"base64_png\":\"\",\"error\":\"Pixel readback requires Win32 PrintWindow capture.\"}";
        return os.str();
    }
    return "{\"ok\":false,\"error\":\"Unsupported editor method\"}";
}

static LRESULT CALLBACK UahBridgeSubclassProc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    if (msg == UAH_WM_PUMP) {
        g_dispatcher.PumpPending();
        return 0;
    }
    return g_orig_wndproc ? CallWindowProcA(g_orig_wndproc, hwnd, msg, wp, lp) : DefWindowProcA(hwnd, msg, wp, lp);
}

extern "C" __declspec(dllexport) unsigned int __cdecl UahBridge_PumpMainThread() {
    return static_cast<unsigned int>(g_dispatcher.PumpPending());
}

extern "C" __declspec(dllexport) int __stdcall UahBridge_AttachWindowPump(HWND editor_hwnd) {
    if (!editor_hwnd || !IsWindow(editor_hwnd)) return 0;
    if (g_pump_hwnd == editor_hwnd && g_orig_wndproc) return 1;
    g_orig_wndproc = reinterpret_cast<WNDPROC>(
        SetWindowLongPtrA(editor_hwnd, GWLP_WNDPROC, reinterpret_cast<LONG_PTR>(UahBridgeSubclassProc))
    );
    if (!g_orig_wndproc) return 0;
    g_pump_hwnd = editor_hwnd;
    g_dispatcher.SetNotifyCallback([]() {
        HWND target = g_pump_hwnd;
        if (target) {
            PostMessageA(target, UAH_WM_PUMP, 0, 0);
        }
    });
    return 1;
}

extern "C" __declspec(dllexport) int __stdcall UahBridge_Init(const char* system_dir_utf8) {
    if (g_bridge_server) return 1;
    g_dispatcher.Reset();
    uah::BridgeConfig cfg;
    if (system_dir_utf8 && system_dir_utf8[0] != '\0') {
        cfg.system_dir = system_dir_utf8;
    } else {
        char exe_dir[MAX_PATH] = {};
        GetModuleFileNameA(nullptr, exe_dir, MAX_PATH);
        std::string dir_str(exe_dir);
        size_t slash = dir_str.find_last_of("\\/");
        cfg.system_dir = (slash != std::string::npos) ? dir_str.substr(0, slash) : ".";
    }
    g_bridge_server = std::make_unique<uah::UahBridgeServer>(
        cfg,
        [](const std::string& method, const std::string& raw) -> std::string {
            return g_dispatcher.InvokeBlocking([&]() {
                return HandleEditorRpcOnMainThread(method, raw);
            });
        },
        []() {
            g_dispatcher.CancelAll();
        }
    );
    if (!g_bridge_server->Start()) {
        g_bridge_server.reset();
        return 0;
    }
    return 1;
}

extern "C" __declspec(dllexport) void __stdcall UahBridge_Shutdown() {
    if (g_pump_hwnd && g_orig_wndproc) {
        SetWindowLongPtrA(g_pump_hwnd, GWLP_WNDPROC, reinterpret_cast<LONG_PTR>(g_orig_wndproc));
    }
    g_pump_hwnd = nullptr;
    g_orig_wndproc = nullptr;
    if (g_bridge_server) {
        g_bridge_server->Stop();
        g_bridge_server.reset();
    }
}

extern "C" BOOL APIENTRY DllMain(HMODULE hModule, DWORD ul_reason_for_call, LPVOID /*lpReserved*/) {
    // Strictly avoid Winsock, threads, or filesystem I/O under OS Loader Lock.
    // Call UahBridge_Init() and UahBridge_Shutdown() outside DllMain.
    if (ul_reason_for_call == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hModule);
    }
    return TRUE;
}
#endif
