import 'dart:async';
import 'dart:io';
import 'dart:math';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:fl_clash/common/common.dart';
import 'package:fl_clash/enum/enum.dart';
import 'package:fl_clash/state.dart';

typedef ProfileFetcher =
    Future<Response<Uint8List>> Function(
      Map<String, Object> extraHeaders, {
      bool forceDirect,
    });

class OrelPendingAck {
  const OrelPendingAck({required this.url, required this.subVer});

  final String url;
  final String subVer;
}

class OrelSync {
  OrelSync._();

  static final OrelSync instance = OrelSync._();

  static final _subUrlPattern = RegExp(
    r'^(https?://[^/]+)/s/([A-Za-z0-9]{8,64})/?$',
  );

  String? _cachedDeviceId;
  final Map<int, OrelPendingAck> _pendingAcks = {};
  Future<void>? _autoUpdateInFlight;
  DateTime? _lastAutoUpdateAt;
  bool _lastAutoUpdateHadError = false;

  Future<String> getDeviceId() async {
    final cached = _cachedDeviceId;
    if (cached != null && cached.isNotEmpty) {
      return cached;
    }
    try {
      final stored = await preferences.getOrelDeviceId();
      if (stored != null && stored.isNotEmpty) {
        _cachedDeviceId = stored;
        return stored;
      }
      final generated = _generateDeviceId();
      await preferences.saveOrelDeviceId(generated);
      _cachedDeviceId = generated;
      return generated;
    } catch (_) {
      final generated = _generateDeviceId();
      _cachedDeviceId = generated;
      return generated;
    }
  }

  String _generateDeviceId() {
    final random = Random.secure();
    final bytes = List<int>.generate(8, (_) => random.nextInt(256));
    final hex = bytes.map((b) => b.toRadixString(16).padLeft(2, '0')).join();
    return 'orel_$hex';
  }

  String getDeviceName() {
    try {
      final host = Platform.localHostname.trim();
      if (host.isNotEmpty && host.toLowerCase() != 'localhost') {
        return host.length > 48 ? host.substring(0, 48) : host;
      }
    } catch (_) {}
    if (Platform.isAndroid) return 'Android';
    if (Platform.isWindows) return 'Windows';
    return Platform.operatingSystem;
  }

  String getAppVersion() {
    try {
      return installedVersionName(globalState.packageInfo.version);
    } catch (_) {
      return '';
    }
  }

  Future<Map<String, Object>> buildHeaders() async {
    final deviceId = await getDeviceId();
    final deviceName = getDeviceName();
    final appVersion = getAppVersion();
    return {
      'X-Orel-Device-Id': deviceId,
      'X-Orel-Device-Name': Uri.encodeComponent(deviceName),
      if (appVersion.isNotEmpty) 'X-Orel-App-Version': appVersion,
      'X-Orel-Platform': Platform.operatingSystem,
    };
  }

  Future<Response<Uint8List>> downloadProfile(
    String url,
    ProfileFetcher fetcher,
  ) async {
    final headers = await buildHeaders();
    final attempts = <({bool forceDirect, Duration delay})>[
      (forceDirect: false, delay: Duration.zero),
      (forceDirect: true, delay: const Duration(milliseconds: 1200)),
      (forceDirect: false, delay: const Duration(milliseconds: 2000)),
    ];

    Object? lastError;
    for (final attempt in attempts) {
      if (attempt.delay > Duration.zero) {
        await Future<void>.delayed(attempt.delay);
      }
      try {
        return await fetcher(headers, forceDirect: attempt.forceDirect);
      } catch (e) {
        lastError = e;
        if (_isNonRetryableHttpError(e)) {
          rethrow;
        }
        commonPrint.log(
          'OrelSync download retry (direct=${attempt.forceDirect}): ${compactError(e)}',
          logLevel: LogLevel.warning,
        );
      }
    }
    throw lastError!;
  }

  bool _isNonRetryableHttpError(Object error) {
    if (error is DioException) {
      final status = error.response?.statusCode;
      if (status != null && status >= 400 && status < 500 && status != 429) {
        return true;
      }
    }
    return false;
  }

  Duration? parseUpdateInterval(Headers headers) {
    final raw = headers['profile-update-interval']?.firstOrNull?.trim();
    if (raw == null || raw.isEmpty) return null;
    final hours = int.tryParse(raw);
    if (hours == null || hours <= 0) return null;
    final clamped = hours.clamp(1, 168);
    return Duration(hours: clamped);
  }

  String extractSubVer(Headers headers, Uint8List bytes) {
    final headerVer = headers['x-orel-sub-ver']?.firstOrNull?.trim();
    if (headerVer != null && headerVer.isNotEmpty) {
      return headerVer;
    }
    var h = 0x811c9dc5;
    for (final b in bytes) {
      h ^= b;
      h = (h * 0x01000193) & 0xffffffff;
    }
    return h.toRadixString(16).padLeft(8, '0');
  }

  void markPendingAck({
    required int profileId,
    required String url,
    required String subVer,
  }) {
    if (url.isEmpty || subVer.isEmpty) return;
    _pendingAcks[profileId] = OrelPendingAck(url: url, subVer: subVer);
  }

  Future<void> notifyProfileApplied(
    int? profileId, {
    required bool applied,
  }) async {
    if (profileId == null) return;
    final pending = _pendingAcks[profileId];
    if (pending == null) return;
    if (applied) {
      _pendingAcks.remove(profileId);
    }

    final match = _subUrlPattern.firstMatch(pending.url.trim());
    if (match == null) return;

    final ackUrl = '${match[1]}/s/${match[2]}/ack';
    final deviceId = await getDeviceId();
    final payload = {
      'deviceId': deviceId,
      'deviceName': getDeviceName(),
      'platform': Platform.operatingSystem,
      'appVersion': getAppVersion(),
      'ver': pending.subVer,
      'applied': applied,
    };

    try {
      await request.postJson(ackUrl, payload);
    } catch (e) {
      commonPrint.log(
        'OrelSync ack failed: ${compactError(e)}',
        logLevel: LogLevel.warning,
      );
    }
  }

  Future<void> maybeAutoUpdate(Future<bool> Function() runner) async {
    if (_autoUpdateInFlight != null) {
      return _autoUpdateInFlight;
    }
    final now = DateTime.now();
    final cooldown = _lastAutoUpdateHadError
        ? const Duration(seconds: 15)
        : const Duration(seconds: 45);
    if (_lastAutoUpdateAt != null &&
        now.difference(_lastAutoUpdateAt!) < cooldown) {
      return;
    }
    _lastAutoUpdateAt = now;
    final future = () async {
      try {
        _lastAutoUpdateHadError = !(await runner());
      } catch (_) {
        _lastAutoUpdateHadError = true;
      } finally {
        _autoUpdateInFlight = null;
      }
    }();
    _autoUpdateInFlight = future;
    return future;
  }
}

final orelSync = OrelSync.instance;
