import 'dart:convert';
import 'dart:io';

import 'package:gridflex_server/src/dispatch.dart';
import 'package:serverpod/protocol.dart' show TableDefinition;
import 'package:serverpod/serverpod.dart';

// HTTP only. No database, accounts, RPC methods or mobile client.
class _Endpoints extends EndpointDispatch {
  @override
  void initializeEndpoints(Server server) {}
}

class _Protocol extends DatabaseSerializationManager {
  @override
  Table? getTableForType(Type t) => null;

  @override
  List<TableDefinition> getTargetTableDefinitions() => const [];
}

class _Comparison extends Route {
  _Comparison(this.study);
  final DispatchStudy study;

  @override
  Future<Result> handleCall(Session session, Request request) async {
    try {
      final data = study.compare(request.url.queryParameters);
      return Response.ok(
        body: Body.fromString(jsonEncode(data), mimeType: MimeType.json),
      );
    } on FormatException {
      return Response.badRequest(
        body: Body.fromString(
          '{"error":"Invalid comparison"}',
          mimeType: MimeType.json,
        ),
      );
    }
  }
}

Future<void> main(List<String> args) async {
  final study = DispatchStudy(await File('assets/cases.jsonl').readAsString());
  final pod = Serverpod(args, _Protocol(), _Endpoints());
  pod.webServer.addRoute(_Comparison(study), '/study');
  pod.webServer.addRoute(StaticRoute.file(File('web/lab/index.html')), '/');
  pod.webServer.addRoute(StaticRoute.directory(Directory('web')));
  await pod.start();
}
