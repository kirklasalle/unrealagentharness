#ifndef UAH_BRIDGE_PROTOCOL_H
#define UAH_BRIDGE_PROTOCOL_H

#include <condition_variable>
#include <cstdlib>
#include <functional>
#include <future>
#include <mutex>
#include <queue>
#include <string>
#include <vector>

namespace uah {

static constexpr const char* kBridgeProtocolVersion = "uah-ue1-bridge/1.0";
static constexpr const char* kHandshakeFilename = "_uah_native_bridge.json";

// Supported JSON-RPC 2.0 methods exposed by the OldUnreal 469e native DLL
static constexpr const char* kMethodPing = "ping";
static constexpr const char* kMethodExec = "exec";
static constexpr const char* kMethodQueryActors = "query_actors";
static constexpr const char* kMethodPointCheck = "point_check";
static constexpr const char* kMethodLineCheck = "line_check";
static constexpr const char* kMethodGetViewportFrame = "get_viewport_frame";

struct BridgeConfig {
    std::string system_dir;
    std::string token;
    int requested_port = 0; // 0 = OS ephemeral port on 127.0.0.1
};

// Constant-time bearer token check
inline bool VerifyBearerToken(const std::string& expected, const std::string& provided) {
    if (expected.empty() || expected.size() != provided.size()) {
        return false;
    }
    unsigned char diff = 0;
    for (size_t i = 0; i < expected.size(); ++i) {
        diff |= static_cast<unsigned char>(expected[i] ^ provided[i]);
    }
    return diff == 0;
}

inline std::string EscapeJsonString(const std::string& input) {
    std::string out;
    out.reserve(input.size() + 16);
    for (char c : input) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\b': out += "\\b"; break;
            case '\f': out += "\\f"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default:
                if (static_cast<unsigned char>(c) < 0x20) {
                    out += ' ';
                } else {
                    out += c;
                }
        }
    }
    return out;
}

inline std::string UnescapeJsonString(const std::string& raw) {
    std::string out;
    out.reserve(raw.size());
    for (size_t i = 0; i < raw.size(); ++i) {
        if (raw[i] == '\\' && i + 1 < raw.size()) {
            char nxt = raw[++i];
            switch (nxt) {
                case '"': out.push_back('"'); break;
                case '\\': out.push_back('\\'); break;
                case '/': out.push_back('/'); break;
                case 'b': out.push_back('\b'); break;
                case 'f': out.push_back('\f'); break;
                case 'n': out.push_back('\n'); break;
                case 'r': out.push_back('\r'); break;
                case 't': out.push_back('\t'); break;
                default: out.push_back(nxt); break;
            }
        } else {
            out.push_back(raw[i]);
        }
    }
    return out;
}

inline bool FindJsonFieldSpan(
    const std::string& json_str,
    const std::string& key,
    size_t& out_start,
    size_t& out_end,
    bool& out_is_string
) {
    std::string needle = "\"" + key + "\"";
    size_t search_from = 0;
    while (search_from < json_str.size()) {
        size_t pos = json_str.find(needle, search_from);
        if (pos == std::string::npos) return false;
        size_t colon = pos + needle.size();
        while (colon < json_str.size() && (json_str[colon] == ' ' || json_str[colon] == '\t')) ++colon;
        if (colon < json_str.size() && json_str[colon] == ':') {
            pos = colon + 1;
            while (pos < json_str.size() && (json_str[pos] == ' ' || json_str[pos] == '\t')) ++pos;
            if (pos >= json_str.size()) return false;
            if (json_str[pos] == '"') {
                out_is_string = true;
                size_t end = pos + 1;
                while (end < json_str.size()) {
                    if (json_str[end] == '\\') {
                        end += (end + 1 < json_str.size()) ? 2 : 1;
                        continue;
                    }
                    if (json_str[end] == '"') {
                        out_start = pos + 1;
                        out_end = end;
                        return true;
                    }
                    ++end;
                }
                return false;
            }
            out_is_string = false;
            size_t end = pos;
            while (end < json_str.size() && json_str[end] != ',' && json_str[end] != '}' &&
                   json_str[end] != ']' && json_str[end] != ' ' && json_str[end] != '\t' &&
                   json_str[end] != '\r' && json_str[end] != '\n') {
                ++end;
            }
            out_start = pos;
            out_end = end;
            return end > pos;
        }
        search_from = pos + needle.size();
    }
    return false;
}

inline std::string ExtractJsonField(const std::string& json_str, const std::string& key) {
    size_t start = 0, end = 0;
    bool is_str = false;
    if (!FindJsonFieldSpan(json_str, key, start, end, is_str)) return "";
    std::string slice = json_str.substr(start, end - start);
    return is_str ? UnescapeJsonString(slice) : slice;
}

inline std::string ExtractJsonIdRaw(const std::string& json_str) {
    size_t start = 0, end = 0;
    bool is_str = false;
    if (!FindJsonFieldSpan(json_str, "id", start, end, is_str)) return "null";
    std::string val = json_str.substr(start, end - start);
    if (is_str) {
        return "\"" + EscapeJsonString(UnescapeJsonString(val)) + "\"";
    }
    if (val == "null") return "null";
    bool is_int = !val.empty();
    for (size_t i = 0; i < val.size(); ++i) {
        char c = val[i];
        if (i == 0 && c == '-' && val.size() > 1) continue;
        if (c < '0' || c > '9') {
            is_int = false;
            break;
        }
    }
    return is_int ? val : "null";
}

inline bool ExtractJsonFloatArray(
    const std::string& json_str,
    const std::string& key,
    std::vector<float>& out_vals,
    size_t expected_count
) {
    out_vals.clear();
    std::string needle = "\"" + key + "\"";
    size_t pos = json_str.find(needle);
    if (pos == std::string::npos) return false;
    pos = json_str.find('[', pos + needle.size());
    if (pos == std::string::npos) return false;
    size_t end = json_str.find(']', pos + 1);
    if (end == std::string::npos) return false;

    std::string slice = json_str.substr(pos + 1, end - pos - 1);
    const char* cur = slice.c_str();
    while (*cur) {
        while (*cur == ' ' || *cur == '\t' || *cur == ',') ++cur;
        if (!*cur) break;
        char* next = nullptr;
        float v = std::strtof(cur, &next);
        if (next == cur) break;
        out_vals.push_back(v);
        cur = next;
    }
    return out_vals.size() >= expected_count;
}

class MainThreadDispatcher {
public:
    using Task = std::function<std::string()>;
    using NotifyCallback = std::function<void()>;

    struct PendingItem {
        Task fn;
        std::promise<std::string> prom;
    };

    void SetNotifyCallback(NotifyCallback cb) {
        std::lock_guard<std::mutex> lock(mu_);
        notify_cb_ = std::move(cb);
    }

    std::string InvokeBlocking(Task task) {
        PendingItem item;
        item.fn = std::move(task);
        std::future<std::string> fut = item.prom.get_future();
        NotifyCallback cb;
        {
            std::lock_guard<std::mutex> lock(mu_);
            if (cancelled_) {
                return "{\"ok\":false,\"error\":\"Bridge shutting down\"}";
            }
            queue_.push(std::move(item));
            cb = notify_cb_;
        }
        cv_.notify_one();
        if (cb) cb();
        return fut.get();
    }

    size_t PumpPending() {
        size_t executed = 0;
        for (;;) {
            PendingItem item;
            {
                std::lock_guard<std::mutex> lock(mu_);
                if (queue_.empty()) break;
                item = std::move(queue_.front());
                queue_.pop();
            }
            try {
                item.prom.set_value(item.fn());
            } catch (...) {
                try {
                    item.prom.set_value("{\"ok\":false,\"error\":\"MainThreadDispatcher exception\"}");
                } catch (...) {}
            }
            ++executed;
        }
        return executed;
    }

    void CancelAll() {
        std::queue<PendingItem> pending;
        {
            std::lock_guard<std::mutex> lock(mu_);
            cancelled_ = true;
            std::swap(pending, queue_);
            notify_cb_ = nullptr;
        }
        while (!pending.empty()) {
            PendingItem item = std::move(pending.front());
            pending.pop();
            try {
                item.prom.set_value("{\"ok\":false,\"error\":\"Bridge shutting down\"}");
            } catch (...) {}
        }
        cv_.notify_all();
    }

    void Reset() {
        std::lock_guard<std::mutex> lock(mu_);
        cancelled_ = false;
    }

private:
    std::mutex mu_;
    std::condition_variable cv_;
    std::queue<PendingItem> queue_;
    NotifyCallback notify_cb_;
    bool cancelled_ = false;
};

} // namespace uah

#endif // UAH_BRIDGE_PROTOCOL_H
