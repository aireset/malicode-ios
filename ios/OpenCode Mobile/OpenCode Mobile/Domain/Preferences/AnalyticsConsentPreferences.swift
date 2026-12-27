import Foundation
import Observation

/// Keeps the existing local preference across updates. No SDK reads this value.
@Observable
final class AnalyticsConsentPreferences {
    static let shared = AnalyticsConsentPreferences()

    private enum StorageKeys {
        static let productAnalyticsConsented = "productAnalyticsConsented"
    }

    /// Preserve the original default for existing profiles.
    static let defaultProductAnalyticsConsented = true

    private let defaults: UserDefaults

    private(set) var productAnalyticsConsented: Bool

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        if defaults.object(forKey: StorageKeys.productAnalyticsConsented) == nil {
            productAnalyticsConsented = Self.defaultProductAnalyticsConsented
        } else {
            productAnalyticsConsented = defaults.bool(forKey: StorageKeys.productAnalyticsConsented)
        }
    }

    func setProductAnalyticsConsented(_ value: Bool) {
        productAnalyticsConsented = value
        defaults.set(value, forKey: StorageKeys.productAnalyticsConsented)
    }

    func clear() {
        defaults.removeObject(forKey: StorageKeys.productAnalyticsConsented)
        productAnalyticsConsented = Self.defaultProductAnalyticsConsented
    }
}
