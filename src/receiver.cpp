#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <signal.h>
#include <unistd.h>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <cerrno>
#include <string>
#include <cstring>
#include <system_error>
#include <charconv>

namespace
{
    volatile sig_atomic_t receiving = true;

    void handle_stop_signal(int /*sig*/)
    {
        receiving = false;
    }
} // namespace

int get_parsed_port(int argc, char *argv[])
{
    int port = 9000; // Default port if --port isn't passed
    const int default_argument_number = 1;
    const int custom_argument_number = 3; // receiver is run with custom port

    if (argc != custom_argument_number && argc != default_argument_number)
    {
        std::cerr << "--Invalid input--\n"
                  << "Usage: receiver [--port <1-65535>] (default port: 9000)\n";
        return -1;
    }

    if (argc == custom_argument_number)
    {
        std::string second_arg = argv[1];

        // 1. Handle custom port
        if (second_arg == "--port")
        {
            // assign port number
            const char *val = argv[2];
            const char *last = val + std::strlen(val);

            int parsed = 0;
            const std::from_chars_result r = std::from_chars(val, last, parsed, 10);

            if (r.ec != std::errc{} || r.ptr != last || parsed < 1 || parsed > 65535)
            {
                std::cerr << "Error: Invalid port " << val << ". Must be an integer between 1-65535.\n";
                return -1;
            }
            else
            {
                port = parsed;
            }
        }
        else
        {
            std::cerr << "Error: unknown option '" << second_arg << "'\n"
                      << "Usage: receiver [--port <1-65535>] (default port: 9000)\n";
            return -1;
        }
    }

    return port;
}

bool install_signal_handlers()
{
    struct sigaction sa{};
    sa.sa_handler = handle_stop_signal;
    sigemptyset(&sa.sa_mask);

    sa.sa_flags = 0;

    if (::sigaction(SIGINT, &sa, nullptr) < 0)
    {
        std::perror("sigaction(SIGINT)");
        return false;
    }

    if (::sigaction(SIGTERM, &sa, nullptr) < 0)
    {
        std::perror("sigaction(SIGTERM)");
        return false;
    }

    return true;
}

int main(int argc, char *argv[])
{

    // Obtain port number
    int port = get_parsed_port(argc, argv);
    if (port == -1)
    {
        return 2; // Exit main with code 2 on bad value
    }

    if (!install_signal_handlers())
    {
        return 1;
    }

    const int fd = ::socket(AF_INET, SOCK_DGRAM, 0);
    if (fd < 0)
    {
        std::perror("socket");
        return 1;
    }

    // Unblock recvfrom every 200ms when no packets arrive
    timeval tv{};
    tv.tv_sec = 0;
    tv.tv_usec = 200000;
    if (::setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv)) < 0)
    {
        std::perror("setsockopt(SO_RCVTIMEO)");
        ::close(fd);
        return 1;
    }

    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(static_cast<uint16_t>(port));
    addr.sin_addr.s_addr = htonl(INADDR_ANY);

    if (::bind(fd, reinterpret_cast<const sockaddr *>(&addr), sizeof(addr)) < 0)
    {
        std::perror("bind");
        ::close(fd);
        return 1;
    }

    std::cerr << "Listening on port " << port << "...\n";

    uint8_t buf[2048];
    sockaddr_in peer{};
    socklen_t peer_len = sizeof(peer);

    uint64_t count = 0;

    // Continue to receive packets
    while (receiving)
    {
        peer_len = sizeof(peer);

        const ssize_t n = ::recvfrom(
            fd, buf, sizeof(buf), 0,
            reinterpret_cast<sockaddr *>(&peer), &peer_len);

        if (n < 0)
        {
            if (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR)
            {
                continue; // No packet within 200ms; loop back and check `receiving`
            }
            std::perror("recvfrom");
            std::cerr << "recvfrom failure. "
                      << "{\"received\": " << count << "}\n";
            ::close(fd);
            return 1;
        }
        count++;
    }

    ::close(fd);

    std::cout << "{\"received\": " << count << "}\n";

    return 0;
}
