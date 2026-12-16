#include "UahBridgeServer.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <bcrypt.h>
#include <sddl.h>
#pragma comment(lib, "ws2_32.lib")
#pragma comment(lib, "bcrypt.lib")
#pragma comment(lib, "advapi32.lib")
#endif

#include <chrono>
#include <cstdio>
#include <filesystem>
#include <sstream>
#include <vector>

namespace uah {

namespace {

std::string GenerateRandomHexToken(size_t bytes = 32) {
    static const char* kHex = "0123456789abcdef";
    std::vector<unsigned char> buf(bytes, 0);
#ifdef _WIN32
    NTSTATUS st = BCryptGenRandom(
        nullptr,
        buf.data(),
        static_cast<ULONG>(buf.size()),
        BCRYPT_USE_SYSTEM_PREFERRED_RNG
    );
    if (st != 0) {
        return "";
    }
#endif
    std::string tok;
    tok.reserve(bytes * 2);
    for (unsigned char b : buf) {
        tok.push_back(kHex[(b >> 4) & 0xF]);
        tok.push_back(kHex[b & 0xF]);
    }
    return tok;
}

#ifdef _WIN32
bool SendAll(SOCKET s, const char* data, size_t len) {
    size_t sent_total = 0;
    while (sent_total < len) {
        int chunk = send(s, data + sent_total, static_cast<int>(len - sent_total), 0);
        if (chunk <= 0) {
            return false;
        }
        sent_total += static_cast<size_t>(chunk);
    }
    return true;
}
#endif

} // namespace

UahBridgeServer::UahBridgeServer(BridgeConfig cfg, CommandHandler handler, std::function<void()> on_stop)
    : cfg_(std::move(cfg)), handler_(std::move(handler)), on_stop_(std::move(on_stop)) {
    if (cfg_.token.empty()) {
        cfg_.token = GenerateRandomHexToken(32);
    }
}

UahBridgeServer::~UahBridgeServer() {
    Stop();
}

bool UahBridgeServer::Start() {
    if (cfg_.token.empty()) {
        return false;
    }
#ifdef _WIN32
    WSADATA wsa{};
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {
        return false;
    }
    SOCKET sock = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (sock == INVALID_SOCKET) {
        WSACleanup();
        return false;
    }

    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(static_cast<u_short>(cfg_.requested_port));
    inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);

    if (bind(sock, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == SOCKET_ERROR) {
        closesocket(sock);
        WSACleanup();
        return false;
    }

    sockaddr_in bound{};
    int bound_len = sizeof(bound);
    getsockname(sock, reinterpret_cast<sockaddr*>(&bound), &bound_len);
    bound_port_ = ntohs(bound.sin_port);

    if (listen(sock, 8) == SOCKET_ERROR) {
        closesocket(sock);
        WSACleanup();
        return false;
    }

    listen_sock_ = static_cast<unsigned long long>(sock);
    WriteHandshakeFile();
    running_.store(true);
    worker_ = std::thread(&UahBridgeServer::AcceptLoop, this);
    return true;
#else
    return false;
#endif
}

void UahBridgeServer::Stop() {
    if (!running_.exchange(false)) {
        RemoveHandshakeFile();
        return;
    }
    if (on_stop_) {
        on_stop_();
    }
#ifdef _WIN32
    SOCKET sock = static_cast<SOCKET>(listen_sock_);
    if (sock != INVALID_SOCKET) {
        closesocket(sock);
        listen_sock_ = static_cast<unsigned long long>(INVALID_SOCKET);
    }
    if (worker_.joinable()) {
        worker_.join();
    }
    WSACleanup();
#endif
    RemoveHandshakeFile();
}

void UahBridgeServer::WriteHandshakeFile() {
    if (cfg_.system_dir.empty()) return;
    std::filesystem::path hs = std::filesystem::path(cfg_.system_dir) / kHandshakeFilename;
    std::filesystem::path tmp = std::filesystem::path(cfg_.system_dir) / (std::string(kHandshakeFilename) + ".tmp");
#ifdef _WIN32
    unsigned long pid = GetCurrentProcessId();
    std::ostringstream payload;
    payload << "{\n"
            << "  \"host\": \"127.0.0.1\",\n"
            << "  \"port\": " << bound_port_ << ",\n"
            << "  \"pid\": " << pid << ",\n"
            << "  \"token\": \"" << EscapeJsonString(cfg_.token) << "\",\n"
            << "  \"protocol\": \"" << kBridgeProtocolVersion << "\"\n"
            << "}\n";
    std::string content = payload.str();

    PSECURITY_DESCRIPTOR pSD = nullptr;
    SECURITY_ATTRIBUTES sa{};
    SECURITY_ATTRIBUTES* pSa = nullptr;
    if (ConvertStringSecurityDescriptorToSecurityDescriptorA("D:P(A;;GA;;;OW)", SDDL_REVISION_1, &pSD, nullptr)) {
        sa.nLength = sizeof(sa);
        sa.lpSecurityDescriptor = pSD;
        sa.bInheritHandle = FALSE;
        pSa = &sa;
    }

    HANDLE hFile = CreateFileA(
        tmp.string().c_str(),
        GENERIC_WRITE,
        0,
        pSa,
        CREATE_ALWAYS,
        FILE_ATTRIBUTE_NORMAL,
        nullptr
    );
    if (pSD) {
        LocalFree(pSD);
    }
    if (hFile != INVALID_HANDLE_VALUE) {
        DWORD written = 0;
        BOOL write_ok = WriteFile(hFile, content.data(), static_cast<DWORD>(content.size()), &written, nullptr);
        CloseHandle(hFile);
        if (write_ok && written == content.size()) {
            MoveFileExA(tmp.string().c_str(), hs.string().c_str(), MOVEFILE_REPLACE_EXISTING);
        } else {
            DeleteFileA(tmp.string().c_str());
        }
    }
#endif
}

void UahBridgeServer::RemoveHandshakeFile() {
    if (cfg_.system_dir.empty()) return;
    std::error_code ec;
    std::filesystem::remove(std::filesystem::path(cfg_.system_dir) / kHandshakeFilename, ec);
}

void UahBridgeServer::AcceptLoop() {
#ifdef _WIN32
    SOCKET listen_s = static_cast<SOCKET>(listen_sock_);
    while (running_.load()) {
        SOCKET client = accept(listen_s, nullptr, nullptr);
        if (client == INVALID_SOCKET) {
            if (!running_.load()) break;
            continue;
        }
        DWORD io_timeout_ms = 5000;
        setsockopt(client, SOL_SOCKET, SO_RCVTIMEO, reinterpret_cast<const char*>(&io_timeout_ms), sizeof(io_timeout_ms));
        setsockopt(client, SOL_SOCKET, SO_SNDTIMEO, reinterpret_cast<const char*>(&io_timeout_ms), sizeof(io_timeout_ms));

        std::string req;
        char buf[4096];
        int n = 0;
        while ((n = recv(client, buf, sizeof(buf), 0)) > 0) {
            req.append(buf, static_cast<size_t>(n));
            if (req.find('\n') != std::string::npos || req.size() > 1048576) {
                break;
            }
        }
        if (!req.empty() && req.size() <= 1048576) {
            std::string resp = DispatchLine(req) + "\n";
            SendAll(client, resp.data(), resp.size());
        }
        closesocket(client);
    }
#endif
}

std::string UahBridgeServer::DispatchLine(const std::string& raw) {
    std::string id_raw = ExtractJsonIdRaw(raw);
    std::string token = ExtractJsonField(raw, "token");
    std::string method = ExtractJsonField(raw, "method");

    if (!VerifyBearerToken(cfg_.token, token)) {
        return "{\"jsonrpc\":\"2.0\",\"id\":" + id_raw + ",\"error\":{\"code\":-32001,\"message\":\"Unauthorized bearer token\"}}";
    }
    if (method == kMethodPing) {
        return "{\"jsonrpc\":\"2.0\",\"id\":" + id_raw + ",\"result\":{\"ok\":true,\"protocol\":\"" + std::string(kBridgeProtocolVersion) + "\"}}";
    }
    std::string result_json = handler_ ? handler_(method, raw) : "{\"ok\":false,\"error\":\"No handler\"}";
    return "{\"jsonrpc\":\"2.0\",\"id\":" + id_raw + ",\"result\":" + result_json + "}";
}

} // namespace uah

#ifdef UAH_STANDALONE_MOCK
int main() {
    uah::BridgeConfig cfg;
    cfg.system_dir = ".";
    uah::UahBridgeServer server(cfg, [](const std::string& method, const std::string&) -> std::string {
        return "{\"ok\":true,\"mock\":true,\"method\":\"" + uah::EscapeJsonString(method) + "\"}";
    });
    if (!server.Start()) {
        std::fprintf(stderr, "Failed to start standalone mock bridge\n");
        return 1;
    }
    std::printf("UahBridgeServer mock listening on 127.0.0.1:%d\n", server.port());
    std::this_thread::sleep_for(std::chrono::seconds(1));
    server.Stop();
    return 0;
}
#endif
