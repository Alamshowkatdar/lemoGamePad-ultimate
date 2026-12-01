//! Build metadata shared by the receiver and the desktop panel.
//!
//! Values come from Cargo and `git` at compile time via `build.rs`, so a binary
//! can report exactly which source produced it. No version literal lives here;
//! `tools/check_versions.py` keeps the user-facing release label canonical.

pub const VERSION: &str = env!("LMBG_VERSION");
pub const GIT_SHA: &str = env!("LMBG_GIT_SHA");

pub fn version_line() -> String {
    format!("lemoGamePad ultimate {VERSION} (git {GIT_SHA})")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn version_line_names_the_build() {
        let line = version_line();
        assert!(line.contains(VERSION));
        assert!(line.contains(GIT_SHA));
    }
}
