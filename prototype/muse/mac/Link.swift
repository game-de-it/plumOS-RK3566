import Cocoa
import Network
import Security

// Discovery only locates a listener. The user authenticates the live TLS
// session at both ends before the secure field can release a token.
final class SetupLink {
    let port: UInt16 = 48671
    var onEvent: (String) -> Void = { _ in }
    private var fd: Int32 = -1
    private var timer: Timer?
    private var link: NWConnection?
    private var buffer = Data()

    func stop() {
        timer?.invalidate()
        timer = nil
        if fd >= 0 { Darwin.close(fd); fd = -1 }
        link?.cancel()
        link = nil
        buffer.removeAll()
    }
    var onLanguage: (String) -> Void = { _ in }
    private var round = 0

    func discover() {
        round = 0
        stop()
        fd = socket(AF_INET, SOCK_DGRAM, 0)
        var one: Int32 = 1
        guard fd >= 0, setsockopt(fd, SOL_SOCKET, SO_BROADCAST, &one, 4) == 0,
              fcntl(fd, F_SETFL, O_NONBLOCK) == 0 else { fail(); return }
        onEvent("discover")
        timer = Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in self?.probe() }
        probe()
    }

    private func probe() {
        guard fd >= 0 else { return }
        var src = sockaddr_in(), bytes = [UInt8](repeating: 0, count: 128)
        var len = socklen_t(MemoryLayout<sockaddr_in>.size)
        for _ in 0..<16 {
            let n = withUnsafeMutablePointer(to: &src) { ptr in
                ptr.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                    recvfrom(fd, &bytes, 128, 0, $0, &len)
                }
            }
            if n < 0 { break }
            if src.sin_port == port.bigEndian {
                let offer = String(decoding:bytes.prefix(n),as:UTF8.self)
                let prefix = "plumOS-Muse-ready-2 "
                if offer.hasPrefix(prefix), offer.count == prefix.count+2 {
                    onLanguage(String(offer.suffix(2)))
                } else if offer == "plumOS-Muse-ready-1" {
                    onLanguage(Strings.systemLanguage)
                } else { continue }
                let address = String(cString: inet_ntoa(src.sin_addr))
                stop()
                connect(address)
                return
            }
        }
        var first: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&first) == 0, let start = first else { return }
        defer { freeifaddrs(start) }
        var node = first
        let payload = Data((round%3==2 ? "plumOS-Muse-discover-1" : "plumOS-Muse-discover-2").utf8)
        round += 1
        while let item = node?.pointee {
            node = item.ifa_next
            guard item.ifa_flags & UInt32(IFF_BROADCAST) != 0, item.ifa_flags & UInt32(IFF_UP) != 0,
                  item.ifa_addr?.pointee.sa_family == UInt8(AF_INET), let addr = item.ifa_dstaddr else { continue }
            var dest = addr.withMemoryRebound(to: sockaddr_in.self, capacity: 1) { $0.pointee }
            dest.sin_port = port.bigEndian
            withUnsafePointer(to: &dest) { ptr in
                ptr.withMemoryRebound(to: sockaddr.self, capacity: 1) { address in
                    _ = payload.withUnsafeBytes { sendto(fd, $0.baseAddress, $0.count, 0, address, len) }
                }
            }
        }
    }
    private func fail() {
        stop()
        onEvent("failed")
    }
    private func connect(_ ip: String) {
        let tls = NWProtocolTLS.Options()
        let opts = tls.securityProtocolOptions
        sec_protocol_options_set_min_tls_protocol_version(opts, .TLSv13)
        // The handheld uses a new, self-signed key for every connection.
        // No application secret is sent until the exporter comparison.
        sec_protocol_options_set_verify_block(opts, { _, _, done in done(true) }, .main)
        let tcp = NWProtocolTCP.Options()
        tcp.connectionTimeout = 6
        tcp.noDelay = true
        let conn = NWConnection(host: .init(ip), port: .init(rawValue: port)!, using: NWParameters(tls: tls, tcp: tcp))
        link = conn
        conn.stateUpdateHandler = { [weak self, weak conn] state in
            guard let self = self, let conn = conn, self.link === conn else { return }
            switch state {
            case .ready:
                let label = "EXPORTER-plumOS-Muse-Setup-v1"
                guard let meta = conn.metadata(definition: NWProtocolTLS.definition) as? NWProtocolTLS.Metadata,
                      let raw = sec_protocol_metadata_create_secret(meta.securityProtocolMetadata,
                            label.utf8.count, label, 4) else { self.fail(); return }
                var value: UInt32 = 0
                for byte in (raw as DispatchData) { value = (value << 8) | UInt32(byte) }
                self.onEvent(String(format: "code %04u %04u", (value/10000)%10000, value%10000))
                self.read(conn)
            case .waiting:
                // macOS may ask for local network permission after discovery.
                // NWConnection resumes automatically once permission is granted.
                self.onEvent("permission")
            case .failed: self.fail()
            default: break
            }
        }
        conn.start(queue: .main)
    }
    private func read(_ conn: NWConnection) {
        conn.receive(minimumIncompleteLength: 1, maximumLength: 4096) { [weak self, weak conn] data, _, eof, err in
            guard let self = self, let conn = conn, self.link === conn else { return }
            if let chunk = data { self.buffer.append(chunk) }
            while let i = self.buffer.firstIndex(of: 10) {
                let s = String(decoding: self.buffer[..<i], as: UTF8.self)
                self.buffer.removeSubrange(...i)
                self.onEvent("wire " + s)
                if self.link !== conn { return }
            }
            if eof || err != nil || self.buffer.count > 2048 { self.fail() } else { self.read(conn) }
        }
    }
    func send(_ line: String) {
        link?.send(content: Data((line+"\n").utf8), completion: .contentProcessed { [weak self, weak current=link] err in
            if err != nil, let self = self, let current = current, self.link === current { self.fail() }
        })
    }
}
