---
description: Fix Android Kotlin/Gradle lint and build failures with minimal changes
agent: kotlin-build-resolver
subagent: true
---

Fix the Android build for: $ARGUMENTS

```bash
cd android
env -u ANDROID_SDK_ROOT ANDROID_HOME="$HOME/Android/Sdk" \
  ./gradlew --offline --no-daemon lintDebug assembleDebug
```

Use the installed SDK. Do not install SDK packages, Build Tools or Gradle
dependencies. Do not change SDK levels or the 29-byte packet parser to silence
a failure. Apply the smallest fix and re-run.

Report the errors fixed, files changed and the final Gradle result.
