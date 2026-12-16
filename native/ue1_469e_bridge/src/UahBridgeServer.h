#ifndef UAH_BRIDGE_SERVER_H
#define UAH_BRIDGE_SERVER_H

#include "UahBridgeProtocol.h"

#include <atomic>
#include <functional>
#include <string>
#include <thread>

namespace uah {

using CommandHandler = std::function<std::string(const std::string& method, const std::string& raw_request)>;

class UahBridgeServer {
public:
    explicit UahBridgeServer(BridgeConfig cfg, CommandHandler handler, std::function<void()> on_stop = nullptr);
    ~UahBridgeServer();

    bool Start();
    void Stop();

    int port() const { return bound_port_; }
    const std::string& token() const { return cfg_.token; }

private:
    void WriteHandshakeFile();
    void RemoveHandshakeFile();
    void AcceptLoop();
    std::string DispatchLine(const std::string& raw);

    BridgeConfig cfg_;
    CommandHandler handler_;
    std::function<void()> on_stop_;
    std::atomic<bool> running_{false};
    int bound_port_ = 0;
    std::thread worker_;
    unsigned long long listen_sock_ = ~0ULL;
};

} // namespace uah

#endif // UAH_BRIDGE_SERVER_H
