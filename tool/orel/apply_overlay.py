#!/usr/bin/env python3
"""Apply minimal OrelClash branding and OrelSync hooks onto a clean FlClash checkout.

Every replacement is strictly asserted: if an upstream release changes any target
snippet, this script exits non-zero so CI refuses to ship a broken build.
"""

from __future__ import annotations

import pathlib
import sys


def read_text(path: pathlib.Path) -> tuple[str, str]:
    raw = path.read_bytes()
    newline = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    return text, newline


def write_text(path: pathlib.Path, text: str, newline: str) -> None:
    path.write_bytes(text.replace("\n", newline).encode("utf-8"))


def replace_exact(
    root: pathlib.Path,
    rel_path: str,
    old: str,
    new: str,
    *,
    label: str,
) -> None:
    path = root / rel_path
    if not path.is_file():
        raise RuntimeError(f"[{label}] missing file: {rel_path}")
    text, newline = read_text(path)
    if new in text:
        print(f"OK (already applied): {label} ({rel_path})")
        return
    count = text.count(old)
    if count != 1:
        raise RuntimeError(
            f"[{label}] expected exactly 1 match in {rel_path}, found {count}.\n"
            f"Target snippet:\n{old}"
        )
    write_text(path, text.replace(old, new, 1), newline)
    print(f"OK: {label} ({rel_path})")


def apply_branding(root: pathlib.Path) -> None:
    # Core identity and auto-update repository
    replace_exact(
        root,
        "lib/common/constant.dart",
        "const appName = 'FlClash';",
        "const appName = 'OrelClash';",
        label="constant.appName",
    )
    replace_exact(
        root,
        "lib/common/constant.dart",
        "const repository = 'concord-net/FlClash';",
        "const repository = 'geometrik32/OrelClash';",
        label="constant.repository",
    )

    # Release file names (OrelClash-X.Y.Z-...)
    replace_exact(
        root,
        "lib/common/release_asset.dart",
        "const releaseFilePrefix = 'FlClash';",
        "const releaseFilePrefix = 'OrelClash';",
        label="release_asset.prefix",
    )

    # Accept vX.Y.Z-orel.N as a published release in packager & updater
    replace_exact(
        root,
        "lib/common/release_version.dart",
        "  bool get isPublished => switch (prerelease) {\n"
        "    [] => build == 0,\n"
        "    ['pre', final number] => _numeric.hasMatch(number),\n"
        "    _ => false,\n"
        "  };",
        "  bool get isPublished => switch (prerelease) {\n"
        "    [] => build == 0,\n"
        "    ['pre', final number] => _numeric.hasMatch(number),\n"
        "    ['orel', final number] => _numeric.hasMatch(number),\n"
        "    _ => false,\n"
        "  };",
        label="release_version.isPublished",
    )

    # Android separate package ID & visible name
    replace_exact(
        root,
        "android/app/build.gradle.kts",
        'applicationId = "com.follow.clash"',
        'applicationId = "ru.aatterra.orelclash"',
        label="android.applicationId",
    )
    replace_exact(
        root,
        "android/common/src/main/res/values/strings.xml",
        '<string name="app_name">FlClash</string>\n'
        '    <string name="service_channel_name">FlClash Service</string>',
        '<string name="app_name">OrelClash</string>\n'
        '    <string name="service_channel_name">OrelClash Service</string>',
        label="android.strings",
    )

    # Windows separate binary, installer identity, and window title
    replace_exact(
        root,
        "windows/CMakeLists.txt",
        'project(FlClash LANGUAGES CXX)\n\n'
        '# The name of the executable created for the application. Change this to change\n'
        '# the on-disk name of your application.\n'
        'set(BINARY_NAME "FlClash")',
        'project(OrelClash LANGUAGES CXX)\n\n'
        '# The name of the executable created for the application. Change this to change\n'
        '# the on-disk name of your application.\n'
        'set(BINARY_NAME "OrelClash")',
        label="windows.cmake",
    )
    replace_exact(
        root,
        "windows/packaging/exe/make_config.yaml",
        "app_id: 728B3532-C74B-4870-9068-BE70FE12A3E6\n"
        "app_name: FlClash\n"
        "publisher: chen08209\n"
        "publisher_url: https://github.com/concord-net/FlClash\n"
        "display_name: FlClash\n"
        "executable_name: FlClash.exe",
        "app_id: A8F4E291-5B3C-4D7E-9A1F-2E8C6D4B903A\n"
        "app_name: OrelClash\n"
        "publisher: geometrik32\n"
        "publisher_url: https://github.com/geometrik32/OrelClash\n"
        "display_name: OrelClash\n"
        "executable_name: OrelClash.exe",
        label="windows.make_config",
    )
    replace_exact(
        root,
        "windows/packaging/exe/inno_setup.iss",
        "Get-Process -Name FlClash,FlClashCore,FlClashHelperService -ErrorAction SilentlyContinue",
        "Get-Process -Name OrelClash,FlClash,FlClashCore,FlClashHelperService -ErrorAction SilentlyContinue",
        label="windows.inno_kill",
    )
    replace_exact(
        root,
        "windows/runner/Runner.rc",
        '            VALUE "CompanyName", "com.follow" "\\0"\n'
        '            VALUE "FileDescription", "FlClash" "\\0"\n'
        '            VALUE "FileVersion", VERSION_AS_STRING "\\0"\n'
        '            VALUE "InternalName", "clash" "\\0"\n'
        '            VALUE "LegalCopyright", "Copyright (C) 2025 com.follow. All rights reserved." "\\0"\n'
        '            VALUE "OriginalFilename", "FlClash.exe" "\\0"\n'
        '            VALUE "ProductName", "clash" "\\0"',
        '            VALUE "CompanyName", "ru.aatterra" "\\0"\n'
        '            VALUE "FileDescription", "OrelClash" "\\0"\n'
        '            VALUE "FileVersion", VERSION_AS_STRING "\\0"\n'
        '            VALUE "InternalName", "OrelClash" "\\0"\n'
        '            VALUE "LegalCopyright", "Copyright (C) 2026 OrelClash. All rights reserved." "\\0"\n'
        '            VALUE "OriginalFilename", "OrelClash.exe" "\\0"\n'
        '            VALUE "ProductName", "OrelClash" "\\0"',
        label="windows.rc",
    )
    replace_exact(
        root,
        "windows/runner/main.cpp",
        'if (!window.Create(L"FlClash", origin, size)) {',
        'if (!window.Create(L"OrelClash", origin, size)) {',
        label="windows.main_cpp",
    )


def apply_orel_sync_hooks(root: pathlib.Path) -> None:
    # 1. Preferences: persist generated Orel device ID
    replace_exact(
        root,
        "lib/common/preferences.dart",
        "  Future<void> clearPreferences() async {\n"
        "    final sharedPreferencesIns = await _store.value;\n"
        "    await sharedPreferencesIns?.clear();\n"
        "  }\n"
        "}",
        "  Future<void> clearPreferences() async {\n"
        "    final sharedPreferencesIns = await _store.value;\n"
        "    await sharedPreferencesIns?.clear();\n"
        "  }\n\n"
        "  Future<String?> getOrelDeviceId() async {\n"
        "    final sharedPreferencesIns = await _store.value;\n"
        "    return sharedPreferencesIns?.getString('orel_device_id');\n"
        "  }\n\n"
        "  Future<void> saveOrelDeviceId(String id) async {\n"
        "    final sharedPreferencesIns = await _store.value;\n"
        "    await sharedPreferencesIns?.setString('orel_device_id', id);\n"
        "  }\n"
        "}",
        label="preferences.orelDeviceId",
    )

    # 2. Request: direct fallback Dio + extra headers + postJson for acks
    replace_exact(
        root,
        "lib/common/request.dart",
        "  late final Dio dio;\n  late final Dio _clashDio;",
        "  late final Dio dio;\n  late final Dio _clashDio;\n  late final Dio _directDio;",
        label="request.directDio_field",
    )
    replace_exact(
        root,
        "lib/common/request.dart",
        "    releaseDio = Dio(BaseOptions(headers: {'User-Agent': browserUa}));",
        "    _directDio = Dio();\n"
        "    _directDio.httpClientAdapter = _OverridesAwareAdapter(() {\n"
        "      final client = HttpClient();\n"
        "      client.findProxy = (Uri uri) {\n"
        "        if (_userAgent case final userAgent?) {\n"
        "          client.userAgent = userAgent();\n"
        "        }\n"
        "        return 'DIRECT';\n"
        "      };\n"
        "      return client;\n"
        "    });\n"
        "    releaseDio = Dio(BaseOptions(headers: {'User-Agent': browserUa}));",
        label="request.directDio_init",
    )
    replace_exact(
        root,
        "lib/common/request.dart",
        "  Future<Response<T>> _download<T>(String url, ResponseType responseType) {\n"
        "    final target = downloadTarget(url);\n"
        "    final cancelToken = CancelToken();\n"
        "    return _clashDio\n"
        "        .getUri<T>(\n"
        "          target.uri,\n"
        "          options: Options(responseType: responseType, headers: target.headers),",
        "  Future<Response<T>> _download<T>(\n"
        "    String url,\n"
        "    ResponseType responseType, {\n"
        "    Map<String, Object>? extraHeaders,\n"
        "    bool forceDirect = false,\n"
        "  }) {\n"
        "    final target = downloadTarget(url);\n"
        "    final headers = <String, Object>{...target.headers, ...?extraHeaders};\n"
        "    final cancelToken = CancelToken();\n"
        "    final client = forceDirect ? _directDio : _clashDio;\n"
        "    return client\n"
        "        .getUri<T>(\n"
        "          target.uri,\n"
        "          options: Options(responseType: responseType, headers: headers),",
        label="request.download_opts",
    )
    replace_exact(
        root,
        "lib/common/request.dart",
        "  Future<Response<Uint8List>> getFileResponseForUrl(String url) async =>\n"
        "      _download<Uint8List>(url, ResponseType.bytes);",
        "  Future<Response<Uint8List>> getFileResponseForUrl(\n"
        "    String url, {\n"
        "    Map<String, Object>? extraHeaders,\n"
        "    bool forceDirect = false,\n"
        "  }) async => _download<Uint8List>(\n"
        "    url,\n"
        "    ResponseType.bytes,\n"
        "    extraHeaders: extraHeaders,\n"
        "    forceDirect: forceDirect,\n"
        "  );\n\n"
        "  Future<void> postJson(String url, Map<String, Object?> data) async {\n"
        "    final uri = Uri.parse(url);\n"
        "    const timeout = Duration(seconds: 8);\n"
        "    Future<void> postWith(Dio client) {\n"
        "      return client\n"
        "          .postUri<void>(\n"
        "            uri,\n"
        "            data: data,\n"
        "            options: Options(\n"
        "              contentType: Headers.jsonContentType,\n"
        "              sendTimeout: timeout,\n"
        "              receiveTimeout: timeout,\n"
        "            ),\n"
        "          )\n"
        "          .timeout(timeout);\n"
        "    }\n\n"
        "    try {\n"
        "      await postWith(_clashDio);\n"
        "      return;\n"
        "    } catch (_) {}\n"
        "    await postWith(_directDio);\n"
        "  }",
        label="request.getFile_and_postJson",
    )

    # 3. Profile model: use OrelSync download, update interval, and pending ack
    replace_exact(
        root,
        "lib/models/profile.dart",
        "import 'package:fl_clash/enum/enum.dart';",
        "import 'package:fl_clash/enum/enum.dart';\n"
        "import 'package:fl_clash/orel/orel_sync.dart';",
        label="profile.import",
    )
    replace_exact(
        root,
        "lib/models/profile.dart",
        "  Future<Profile?> _update(\n"
        "    ValidateConfig validate,\n"
        "    bool Function()? accept,\n"
        "  ) async {\n"
        "    final response = await request.getFileResponseForUrl(url);\n"
        "    final disposition = response.headers.firstValue('content-disposition');\n"
        "    final userinfo = response.headers.firstValue('subscription-userinfo');\n"
        "    return copyWith(\n"
        "      label: label.takeFirstValid([\n"
        "        getFileNameForDisposition(disposition),\n"
        "        defaultLabel,\n"
        "      ]),\n"
        "      subscriptionInfo: SubscriptionInfo.formHString(userinfo),\n"
        "    )._saveFile(\n"
        "      decompressUnlabeled(response.data ?? Uint8List(0)),\n"
        "      validate: validate,\n"
        "      accept: accept,\n"
        "    );\n"
        "  }",
        "  Future<Profile?> _update(\n"
        "    ValidateConfig validate,\n"
        "    bool Function()? accept,\n"
        "  ) async {\n"
        "    final response = await orelSync.downloadProfile(\n"
        "      url,\n"
        "      (extraHeaders, {bool forceDirect = false}) =>\n"
        "          request.getFileResponseForUrl(\n"
        "            url,\n"
        "            extraHeaders: extraHeaders,\n"
        "            forceDirect: forceDirect,\n"
        "          ),\n"
        "    );\n"
        "    final disposition = response.headers.firstValue('content-disposition');\n"
        "    final userinfo = response.headers.firstValue('subscription-userinfo');\n"
        "    final interval = orelSync.parseUpdateInterval(response.headers);\n"
        "    final rawBytes = decompressUnlabeled(response.data ?? Uint8List(0));\n"
        "    final subVer = orelSync.extractSubVer(response.headers, rawBytes);\n"
        "    final saved = await copyWith(\n"
        "      label: label.takeFirstValid([\n"
        "        getFileNameForDisposition(disposition),\n"
        "        defaultLabel,\n"
        "      ]),\n"
        "      autoUpdateDuration: interval ?? autoUpdateDuration,\n"
        "      subscriptionInfo: SubscriptionInfo.formHString(userinfo),\n"
        "    )._saveFile(\n"
        "      rawBytes,\n"
        "      validate: validate,\n"
        "      accept: accept,\n"
        "    );\n"
        "    if (saved != null) {\n"
        "      orelSync.markPendingAck(profileId: id, url: url, subVer: subVer);\n"
        "    }\n"
        "    return saved;\n"
        "  }",
        label="profile.update_hook",
    )

    # 4. Actions: import OrelSync, save interval, acknowledge applied profile
    replace_exact(
        root,
        "lib/providers/action.dart",
        "import 'package:fl_clash/models/models.dart';",
        "import 'package:fl_clash/models/models.dart';\n"
        "import 'package:fl_clash/orel/orel_sync.dart';",
        label="action.import",
    )
    replace_exact(
        root,
        "lib/providers/actions/profiles.dart",
        "      final saved = latest.copyWith(\n"
        "        label: latest.label.takeFirstValid([updated.label]),\n"
        "        subscriptionInfo: updated.subscriptionInfo,\n"
        "        lastUpdateDate: updated.lastUpdateDate,\n"
        "      );",
        "      final saved = latest.copyWith(\n"
        "        label: latest.label.takeFirstValid([updated.label]),\n"
        "        autoUpdateDuration: updated.autoUpdateDuration,\n"
        "        subscriptionInfo: updated.subscriptionInfo,\n"
        "        lastUpdateDate: updated.lastUpdateDate,\n"
        "      );",
        label="profiles.save_interval",
    )
    replace_exact(
        root,
        "lib/providers/actions/profiles.dart",
        "      unawaited(\n"
        "        ref.read(clashProvidersActionProvider.notifier).applyIfReferenced(\n"
        "          ProviderKind.proxy,\n"
        "          {label},\n"
        "          force: true,\n"
        "        ),\n"
        "      );",
        "      unawaited(\n"
        "        ref.read(clashProvidersActionProvider.notifier).applyIfReferenced(\n"
        "          ProviderKind.proxy,\n"
        "          {label},\n"
        "          force: true,\n"
        "        ),\n"
        "      );\n"
        "      unawaited(orelSync.notifyProfileApplied(profile.id, applied: true));",
        label="profiles.ack_non_active",
    )
    replace_exact(
        root,
        "lib/providers/actions/setup.dart",
        "  Future<bool> applyProfile({bool silence = false, bool force = false}) async {\n"
        "    return _settleSetup(await runSetup(force: force, silence: silence));\n"
        "  }",
        "  Future<bool> applyProfile({bool silence = false, bool force = false}) async {\n"
        "    final applied = await _settleSetup(\n"
        "      await runSetup(force: force, silence: silence),\n"
        "    );\n"
        "    unawaited(\n"
        "      orelSync.notifyProfileApplied(\n"
        "        ref.read(currentProfileIdProvider),\n"
        "        applied: applied,\n"
        "      ),\n"
        "    );\n"
        "    return applied;\n"
        "  }",
        label="setup.ack_applied",
    )

    # 5. Application lifecycle: trigger due updates on resume & network change
    replace_exact(
        root,
        "lib/application.dart",
        "import 'package:fl_clash/manager/manager.dart';",
        "import 'package:fl_clash/manager/manager.dart';\n"
        "import 'package:fl_clash/orel/orel_sync.dart';",
        label="application.import",
    )
    replace_exact(
        root,
        "lib/application.dart",
        "class ApplicationState extends ConsumerState<Application> {",
        "class ApplicationState extends ConsumerState<Application>\n"
        "    with WidgetsBindingObserver {",
        label="application.observer_mixin",
    )
    replace_exact(
        root,
        "lib/application.dart",
        "  void initState() {\n"
        "    super.initState();\n"
        "    SystemNavigator.setFrameworkHandlesBack(true);",
        "  void initState() {\n"
        "    super.initState();\n"
        "    WidgetsBinding.instance.addObserver(this);\n"
        "    SystemNavigator.setFrameworkHandlesBack(true);",
        label="application.add_observer",
    )
    replace_exact(
        root,
        "lib/application.dart",
        "  void _autoUpdateProfilesTask() {\n"
        "    _autoUpdateProfilesTaskTimer = Timer(const Duration(minutes: 20), () async {\n"
        "      await ref.read(resourcesActionProvider.notifier).autoUpdate();",
        "  @override\n"
        "  void didChangeAppLifecycleState(AppLifecycleState state) {\n"
        "    if (state == AppLifecycleState.resumed) {\n"
        "      unawaited(_triggerOrelAutoUpdate());\n"
        "    }\n"
        "  }\n\n"
        "  Future<void> _triggerOrelAutoUpdate() {\n"
        "    return orelSync.maybeAutoUpdate(() async {\n"
        "      await ref.read(resourcesActionProvider.notifier).autoUpdate();\n"
        "      return true;\n"
        "    });\n"
        "  }\n\n"
        "  void _autoUpdateProfilesTask() {\n"
        "    _autoUpdateProfilesTaskTimer = Timer(const Duration(minutes: 20), () async {\n"
        "      await _triggerOrelAutoUpdate();",
        label="application.auto_update_hook",
    )
    replace_exact(
        root,
        "lib/application.dart",
        "    _preHasVpn = state.vpn;\n"
        "    // Android's NetworkObserver tells the Core about a new network itself.",
        "    _preHasVpn = state.vpn;\n"
        "    Future<void>.delayed(const Duration(seconds: 2), () {\n"
        "      if (mounted) {\n"
        "        unawaited(_triggerOrelAutoUpdate());\n"
        "      }\n"
        "    });\n"
        "    // Android's NetworkObserver tells the Core about a new network itself.",
        label="application.connectivity_hook",
    )
    replace_exact(
        root,
        "lib/application.dart",
        "  void dispose() {\n"
        "    linkManager.destroy();",
        "  void dispose() {\n"
        "    WidgetsBinding.instance.removeObserver(this);\n"
        "    linkManager.destroy();",
        label="application.remove_observer",
    )


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: apply_overlay.py <upstream-flclash-root>", file=sys.stderr)
        return 2
    root = pathlib.Path(sys.argv[1]).resolve()
    if not (root / "pubspec.yaml").is_file():
        print(f"Not a FlClash checkout: {root}", file=sys.stderr)
        return 2
    apply_branding(root)
    apply_orel_sync_hooks(root)
    print("All OrelClash branding and OrelSync hooks applied successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
