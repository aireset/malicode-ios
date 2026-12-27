import Foundation
import Testing
@testable import OpenCode_Mobile

@MainActor
struct LocalServicesTests {
    @Test func feedbackUsesTheSystemShareSheet() {
        #expect(OpenCodeReleaseObservability.makeFeedbackSubmitter() is ShareFeedbackSubmitter)
    }

    @Test func pushDoesNotRequestMessagingCredentials() async throws {
        let messaging = PushMessagingFactory.make()
        #expect(!messaging.isAvailable)
        let token = try await messaging.token()
        #expect(token == nil)
    }

    @Test func appBundleOmitsServiceConfiguration() {
        #expect(Bundle.main.url(forResource: "GoogleService-Info", withExtension: "plist") == nil)
    }
}
