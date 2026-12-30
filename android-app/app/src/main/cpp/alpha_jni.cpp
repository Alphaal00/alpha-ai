#include <jni.h>
#include <algorithm>
#include <cstdint>
#include <vector>

#include "alpha_core.h"

extern "C" JNIEXPORT jbyteArray JNICALL
Java_com_mohammadamin_alphaai60_NativeAlphaCore_nativeProcess(
        JNIEnv *env, jclass, jbyteArray input_array) {
    if (input_array == nullptr) {
        return nullptr;
    }

    const jsize input_length = env->GetArrayLength(input_array);
    if (input_length <= 0 || input_length > 1024 * 1024) {
        return nullptr;
    }

    std::vector<uint8_t> input(static_cast<size_t>(input_length));
    env->GetByteArrayRegion(
            input_array, 0, input_length,
            reinterpret_cast<jbyte *>(input.data()));
    if (env->ExceptionCheck()) {
        env->ExceptionClear();
        return nullptr;
    }

    constexpr size_t kInitialOutputCapacity = 4096;
    constexpr size_t kMaximumOutputCapacity = 64 * 1024;
    std::vector<uint8_t> output(kInitialOutputCapacity);

    size_t required = alpha_core_process(
            input.data(), input.size(), output.data(), output.size());
    if (required == 0 || required > kMaximumOutputCapacity) {
        return nullptr;
    }

    if (required > output.size()) {
        output.resize(required);
        const size_t written = alpha_core_process(
                input.data(), input.size(), output.data(), output.size());
        if (written != required) {
            return nullptr;
        }
    }

    jbyteArray result = env->NewByteArray(static_cast<jsize>(required));
    if (result == nullptr) {
        return nullptr;
    }
    env->SetByteArrayRegion(
            result, 0, static_cast<jsize>(required),
            reinterpret_cast<const jbyte *>(output.data()));
    if (env->ExceptionCheck()) {
        env->DeleteLocalRef(result);
        env->ExceptionClear();
        return nullptr;
    }
    return result;
}
