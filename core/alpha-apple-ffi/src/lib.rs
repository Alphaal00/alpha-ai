use std::{ffi::c_char, slice, str};

/// Returns the NUL-terminated version string for C/Swift/JNI callers.
#[no_mangle]
pub extern "C" fn alpha_core_version() -> *const c_char {
    b"7.0.0\0".as_ptr().cast()
}

/// Converts a UTF-8 input to an offline response in a caller-owned buffer.
/// Returns required bytes (excluding NUL), or 0 for invalid input.
#[no_mangle]
pub unsafe extern "C" fn alpha_core_process(
    input: *const u8,
    input_len: usize,
    output: *mut u8,
    output_capacity: usize,
) -> usize {
    if input.is_null() || input_len == 0 || input_len > 1_048_576 || (output.is_null() && output_capacity != 0) {
        return 0;
    }
    let bytes = unsafe { slice::from_raw_parts(input, input_len) };
    let Ok(text) = str::from_utf8(bytes) else { return 0 };
    let response = alpha_core::process_text(text);
    let required = response.len();
    if output_capacity < required {
        return required;
    }
    if required > 0 {
        unsafe { std::ptr::copy_nonoverlapping(response.as_ptr(), output, required) };
    }
    required
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exports_version() {
        let version = unsafe { std::ffi::CStr::from_ptr(alpha_core_version()) };
        assert_eq!(version.to_str().unwrap(), alpha_core::CORE_VERSION);
    }

    #[test]
    fn exports_utf8_processing_function() {
        let input = "سلام".as_bytes();
        let mut output = [0u8; 256];
        let written = unsafe {
            alpha_core_process(
                input.as_ptr(),
                input.len(),
                output.as_mut_ptr(),
                output.len(),
            )
        };
        assert!(written > 0 && written <= output.len());
        assert!(std::str::from_utf8(&output[..written]).unwrap().starts_with("سلام"));
    }

    #[test]
    fn reports_required_capacity_without_partial_write() {
        let input = "سلام".as_bytes();
        let mut output = [0xA5u8; 1];
        let required = unsafe {
            alpha_core_process(input.as_ptr(), input.len(), output.as_mut_ptr(), output.len())
        };
        assert!(required > output.len());
        assert_eq!(output, [0xA5u8]);
    }
    #[test]
    fn supports_capacity_query_without_output_buffer() {
        let input = "سلام".as_bytes();
        let required = unsafe { alpha_core_process(input.as_ptr(), input.len(), std::ptr::null_mut(), 0) };
        assert!(required > 0);
    }

    #[test]
    fn rejects_invalid_utf8() {
        let input = [0xFFu8];
        let mut output = [0u8; 64];
        let result = unsafe { alpha_core_process(input.as_ptr(), input.len(), output.as_mut_ptr(), output.len()) };
        assert_eq!(result, 0);
    }

}
