import Foundation
import Testing
@testable import OpenCode_Mobile

@MainActor
struct PairingCodeRedeemerTests {
    @Test func connectLinkExchangesCodeForTheConnectionPassword() async throws {
        let payload = try PairingQRPayload.parse("https://example.com/auth/connect/abc_DEF-123").get()
        let session = makeSession()
        defer { session.invalidateAndCancel() }
        let code = try #require(payload.code)
        let token = try await PairingCodeRedeemer(session: session).redeem(baseURL: payload.baseURL, code: code)
        let connection = ServerConnection(
            baseURL: try #require(URL(string: payload.baseURL)),
            username: payload.username,
            password: token
        )

        let request = connection.authorizedRequest(path: "api/info")
        #expect(request.url?.absoluteString == "https://example.com/api/info")
        let expected = Data("opencode:test-token".utf8).base64EncodedString()
        #expect(request.value(forHTTPHeaderField: "Authorization") == "Basic " + expected)
    }

    @Test(arguments: ["used", "expired"])
    func rejectedCodeIsReportedAsExpired(code: String) async {
        let session = makeSession()
        defer { session.invalidateAndCancel() }
        await #expect(throws: PairingCodeRedeemError.expired) {
            try await PairingCodeRedeemer(session: session).redeem(baseURL: "https://example.com", code: code)
        }
    }

    @Test(arguments: ["empty", "invalid"])
    func badResponseDoesNotBecomeAPassword(code: String) async {
        let session = makeSession()
        defer { session.invalidateAndCancel() }
        await #expect(throws: PairingCodeRedeemError.unreachable) {
            try await PairingCodeRedeemer(session: session).redeem(baseURL: "https://example.com", code: code)
        }
    }

    private func makeSession() -> URLSession {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.protocolClasses = [PairingURLProtocol.self]
        return URLSession(configuration: configuration)
    }
}

private final class PairingURLProtocol: URLProtocol, @unchecked Sendable {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        guard let url = request.url,
              url.host == "example.com",
              request.httpMethod == "GET",
              request.value(forHTTPHeaderField: "Accept") == "application/json",
              request.value(forHTTPHeaderField: "Authorization") == nil,
              !request.httpShouldHandleCookies else {
            client?.urlProtocol(self, didFailWithError: URLError(.badURL))
            return
        }
        let (status, body) = switch url.path {
        case "/auth/connect/abc_DEF-123": (200, #"{"token":"test-token"}"#)
        case "/auth/connect/used": (401, "{}")
        case "/auth/connect/expired": (403, "{}")
        case "/auth/connect/empty": (200, #"{"token":""}"#)
        case "/auth/connect/invalid": (200, "not JSON")
        default: (404, "{}")
        }
        let response = HTTPURLResponse(url: url, statusCode: status, httpVersion: nil, headerFields: nil)!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(body.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}
