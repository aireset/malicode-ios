import Foundation

/// Interface shared with the push registration logic and its test doubles.
protocol PushMessaging: AnyObject, Sendable {
    /// Whether the build has a messaging provider and can offer push.
    var isAvailable: Bool { get }
    /// The current FCM token, waiting a few seconds for the APNs token first.
    func token() async throws -> String?
    func appCheckToken() async throws -> String
    /// The APNs device token from `application(_:didRegisterForRemoteNotificationsWithDeviceToken:)`.
    func setAPNsToken(_ token: Data)
    /// Yields each time FCM hands out a new token.
    func tokenChanges() -> AsyncStream<Void>
}

/// Reads `OpenCodePushRelayURL` (the `PUSH_RELAY_URL` build setting) from the app's Info.plist.
enum PushBuildConfiguration {
    static let relayURLKey = "OpenCodePushRelayURL"

    /// The relay origin, or nil when the build has none (local and public builds).
    static func relayOrigin(_ bundle: Bundle = .main) -> String? {
        guard let value = bundle.object(forInfoDictionaryKey: relayURLKey) as? String else { return nil }
        return RelayClient.normalizedOrigin(value)
    }
}

enum PushMessagingFactory {
    static func make() -> any PushMessaging {
        UnavailablePushMessaging()
    }
}

/// MaliCode has no messaging provider, even when a relay URL is supplied.
final class UnavailablePushMessaging: PushMessaging, @unchecked Sendable {
    var isAvailable: Bool { false }
    func token() async throws -> String? { nil }
    func appCheckToken() async throws -> String { throw RelayClientError.appCheckUnavailable }
    func setAPNsToken(_: Data) {}
    func tokenChanges() -> AsyncStream<Void> { AsyncStream { $0.finish() } }
}
