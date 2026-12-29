/// Contract for the independent ALPHA neural engine.
abstract interface class AlphaEngine {
  Future<String> generate(String prompt);
}

/// Explicit placeholder; no fabricated model responses.
class UnavailableAlphaEngine implements AlphaEngine {
  @override
  Future<String> generate(String prompt) async =>
      'موتور محلی ALPHA هنوز به این نسخه متصل نشده است.';
}
