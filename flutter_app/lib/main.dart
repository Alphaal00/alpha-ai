import 'package:flutter/material.dart';
import 'alpha_engine.dart';

void main() => runApp(AlphaApp(engine: UnavailableAlphaEngine()));

class AlphaApp extends StatelessWidget {
  const AlphaApp({super.key, required this.engine});
  final AlphaEngine engine;
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'ALPHA AI 6.0',
    debugShowCheckedModeBanner: false,
    theme: ThemeData.dark(useMaterial3: true).copyWith(
      colorScheme: ColorScheme.fromSeed(seedColor: Colors.green, brightness: Brightness.dark),
      scaffoldBackgroundColor: const Color(0xff101311),
    ),
    home: Directionality(textDirection: TextDirection.rtl, child: ChatPage(engine: engine)),
  );
}

class ChatPage extends StatefulWidget {
  const ChatPage({super.key, required this.engine});
  final AlphaEngine engine;
  @override
  State<ChatPage> createState() => _ChatPageState();
}

class _ChatPageState extends State<ChatPage> {
  final input = TextEditingController();
  final scroll = ScrollController();
  final messages = <({bool user, String text})>[];
  bool busy = false;

  Future<void> send() async {
    final prompt = input.text.trim();
    if (prompt.isEmpty || busy) return;
    setState(() { messages.add((user: true, text: prompt)); input.clear(); busy = true; });
    try {
      final reply = await widget.engine.generate(prompt);
      if (mounted) setState(() => messages.add((user: false, text: reply)));
    } catch (_) {
      if (mounted) setState(() => messages.add((user: false, text: 'خطا در اجرای موتور ALPHA')));
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  void dispose() { input.dispose(); scroll.dispose(); super.dispose(); }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('ALPHA AI 6.0'), actions: [
      IconButton(onPressed: busy ? null : () => setState(messages.clear), icon: const Icon(Icons.add_comment_outlined), tooltip: 'گفتگوی جدید'),
    ]),
    body: Center(child: ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 760),
      child: Column(children: [
        Expanded(child: ListView.builder(
          controller: scroll, padding: const EdgeInsets.all(16), itemCount: messages.length,
          itemBuilder: (_, i) {
            final m = messages[i];
            return Align(alignment: m.user ? Alignment.centerRight : Alignment.centerLeft,
              child: Card(child: Padding(padding: const EdgeInsets.all(12), child: Text(m.text))));
          },
        )),
        if (busy) const LinearProgressIndicator(),
        SafeArea(child: Padding(padding: const EdgeInsets.all(12), child: Row(children: [
          Expanded(child: TextField(controller: input, textDirection: TextDirection.rtl,
            onSubmitted: (_) => send(), decoration: const InputDecoration(hintText: 'پیامتان را بنویسید...', border: OutlineInputBorder()))),
          IconButton(onPressed: busy ? null : send, icon: const Icon(Icons.send), tooltip: 'ارسال'),
        ]))),
      ]),
    )),
  );
}
