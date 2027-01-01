import Foundation

@_silgen_name("alpha_core_version")
private func alphaCoreVersionNative() -> UnsafePointer<CChar>

@_silgen_name("alpha_core_process")
private func alphaCoreProcessNative(
    _ input: UnsafePointer<UInt8>?,
    _ inputLength: Int,
    _ output: UnsafeMutablePointer<UInt8>?,
    _ outputCapacity: Int
) -> Int

/// Swift boundary for the same offline Rust engine used by Android and desktop.
public enum AlphaCoreAdapter {
    public static var version: String {
        String(cString: alphaCoreVersionNative())
    }

    /// Returns nil for invalid/empty input or if the native core cannot process it.
    public static func process(
        _ text: String,
        maximumOutputBytes: Int = 65_536
    ) -> String? {
        guard !text.isEmpty,
              maximumOutputBytes > 0,
              maximumOutputBytes <= 1_048_576 else {
            return nil
        }

        let input = Array(text.utf8)
        guard !input.isEmpty else { return nil }

        var output = [UInt8](
            repeating: 0,
            count: min(max(256, input.count * 8), maximumOutputBytes)
        )

        let required = input.withUnsafeBufferPointer { inputBuffer in
            output.withUnsafeMutableBufferPointer { outputBuffer in
                alphaCoreProcessNative(
                    inputBuffer.baseAddress,
                    inputBuffer.count,
                    outputBuffer.baseAddress,
                    outputBuffer.count
                )
            }
        }

        guard required > 0, required <= maximumOutputBytes else {
            return nil
        }

        if required > output.count {
            output = [UInt8](repeating: 0, count: required)
            let written = input.withUnsafeBufferPointer { inputBuffer in
                output.withUnsafeMutableBufferPointer { outputBuffer in
                    alphaCoreProcessNative(
                        inputBuffer.baseAddress,
                        inputBuffer.count,
                        outputBuffer.baseAddress,
                        outputBuffer.count
                    )
                }
            }
            guard written == required else { return nil }
        }

        return String(bytes: output.prefix(required), encoding: .utf8)
    }
}
