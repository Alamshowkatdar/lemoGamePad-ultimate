use std::process::Command;

fn short_git_sha() -> String {
    Command::new("git")
        .args(["rev-parse", "--short=12", "HEAD"])
        .output()
        .ok()
        .filter(|output| output.status.success())
        .and_then(|output| String::from_utf8(output.stdout).ok())
        .map(|sha| sha.trim().to_string())
        .filter(|sha| !sha.is_empty())
        .unwrap_or_else(|| "unknown".into())
}

fn main() {
    // Embed build identity in both binaries so --version and the panel's About
    // section refer to the exact source that was compiled.
    let version = std::env::var("CARGO_PKG_VERSION").unwrap_or_else(|_| "unknown".into());
    let git_sha = short_git_sha();
    println!("cargo:rustc-env=LMBG_VERSION={version}");
    println!("cargo:rustc-env=LMBG_GIT_SHA={git_sha}");
    println!("cargo:rerun-if-env-changed=CARGO_PKG_VERSION");
    println!("cargo:rerun-if-changed=../.git/HEAD");

    // The ViGEm client is only needed by the Windows pad backend. Building it
    // into the EXE avoids a separate ViGEmClient.dll at runtime.
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows") {
        return;
    }

    let root = std::path::Path::new("..").join("vendor/vigembus/client");
    for path in [
        "src/ViGEmClient.cpp",
        "src/Internal.h",
        "src/UniUtil.h",
        "include/ViGEm/Client.h",
        "include/ViGEm/Common.h",
        "include/ViGEm/km/BusShared.h",
    ] {
        println!("cargo:rerun-if-changed={}", root.join(path).display());
    }

    let mut build = cc::Build::new();
    build
        .cpp(true)
        .file(root.join("src/ViGEmClient.cpp"))
        .include(root.join("include"))
        .include(root.join("src"))
        .define("WIN32_LEAN_AND_MEAN", None)
        .define("_LIB", None)
        .flag_if_supported("/EHsc");

    let env = std::env::var("CARGO_CFG_TARGET_ENV").unwrap_or_default();
    if env == "msvc" {
        // Match Rust's dynamic CRT instead of the upstream project's /MT.
        build.flag_if_supported("/MD");
    }
    build.compile("vigemclient");

    println!("cargo:rustc-link-lib=dylib=setupapi");
    if env == "gnu" {
        println!("cargo:rustc-link-lib=dylib=stdc++");
    }
}
