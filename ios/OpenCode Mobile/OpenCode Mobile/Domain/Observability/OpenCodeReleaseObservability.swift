/// MaliCode keeps the preference on the device and uses the system share
/// sheet for feedback in every build configuration.
enum OpenCodeReleaseObservability {
    static func makeFeedbackSubmitter() -> any FeedbackSubmitter {
        ShareFeedbackSubmitter()
    }

    static func setProductAnalyticsConsented(_ value: Bool) {
        AnalyticsConsentPreferences.shared.setProductAnalyticsConsented(value)
    }
}
