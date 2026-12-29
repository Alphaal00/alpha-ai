import 'package:alpha_app/main.dart';
import 'package:alpha_app/alpha_engine.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeEngine implements AlphaEngine {
  @override
  Future<String> generate(String prompt) async => 'پاسخ آزمایشی';
}

void main() {
  testWidgets('sends message through engine', (tester) async {
    await tester.pumpWidget(AlphaApp(engine: FakeEngine()));
    await tester.enterText(find.byType(TextField), 'سلام');
    await tester.tap(find.byIcon(Icons.send));
    await tester.pumpAndSettle();
    expect(find.text('سلام'), findsOneWidget);
    expect(find.text('پاسخ آزمایشی'), findsOneWidget);
  });
}
