import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:fl_clash/orel/orel_sync.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('OrelSync', () {
    test('parseUpdateInterval reads and clamps hours header', () {
      expect(
        orelSync.parseUpdateInterval(
          Headers.fromMap({
            'profile-update-interval': ['1'],
          }),
        ),
        const Duration(hours: 1),
      );
      expect(
        orelSync.parseUpdateInterval(
          Headers.fromMap({
            'profile-update-interval': ['500'],
          }),
        ),
        const Duration(hours: 168),
      );
      expect(
        orelSync.parseUpdateInterval(
          Headers.fromMap({
            'profile-update-interval': ['0'],
          }),
        ),
        isNull,
      );
      expect(orelSync.parseUpdateInterval(Headers()), isNull);
    });

    test('extractSubVer prefers server header and falls back to FNV-1a', () {
      final bytes = Uint8List.fromList([1, 2, 3]);
      expect(
        orelSync.extractSubVer(
          Headers.fromMap({
            'x-orel-sub-ver': ['abcd1234'],
          }),
          bytes,
        ),
        'abcd1234',
      );
      expect(orelSync.extractSubVer(Headers(), bytes).length, 8);
    });

    test('downloadProfile falls back to DIRECT on transient error', () async {
      final calls = <bool>[];
      final res = await orelSync.downloadProfile(
        'https://example.com/s/test123456',
        (headers, {bool forceDirect = false}) async {
          calls.add(forceDirect);
          expect(headers['X-Orel-Device-Id'], isNotEmpty);
          if (!forceDirect) {
            throw DioException.connectionTimeout(
              timeout: const Duration(seconds: 5),
              requestOptions: RequestOptions(path: 'https://example.com'),
            );
          }
          return Response<Uint8List>(
            data: Uint8List.fromList([123, 125]),
            statusCode: 200,
            requestOptions: RequestOptions(path: 'https://example.com'),
          );
        },
      );
      expect(calls, [false, true]);
      expect(res.statusCode, 200);
    });
  });
}
