# Kernel sources and build inputs

The ROM supplies the kernel. RC2 does not replace it. The build uses the exact original OTA to obtain the kernel, DTB, DTBO and platform modules. No user partition dumps are distributed.

The extracted Linux Image identifies **6.1.177-android14-11-g314e8eee1d9c-lufrz**. All 218 inspected platform modules report the same version. The [embedded configuration](rom.config) identifies Android Clang 22.0.2. The compressed Image SHA-256 is `4e7c38299c3203c6e02bc7e62fbf950e860275a079c25fb6b1df7ab1cc0adfdc`.

| Component | Upstream revision | Evidence |
|---|---|---|
| [Linux 6.1](https://github.com/lufrz/android_kernel_6.1_nothing_mt6878/tree/314e8eee1d9c29c8ac58b273b5a9f35facdf7a2c) | 314e8eee1d9c | Kernel version suffix and source Makefile match |
| [Device modules](https://github.com/lufrz/android_kernel_device_modules_6.1_nothing_mt6878/tree/e389c850627674d8e0e65e2f71adbb011ca19c8a) | e389c8506276 | Candidate from the Tetris branch near build time |
| [Vendor modules](https://github.com/lufrz/android_kernel_modules_nothing_mt6878/tree/9640b2ebbdbfc978e33211ab11ea31a32d696e70) | 9640b2ebbdbf | Candidate from the Tetris branch near build time |

The release includes source archives for these revisions. The device module archive excludes the MediaTek signing key. The Linux archive excludes the unrelated x86 SGX self-test key. Exact module provenance and binary reproduction of the ROM kernel have not been confirmed. Use the supplied archives for source review only. They are not flashable.
