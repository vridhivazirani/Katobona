import React, { useState } from "react";
import { ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View } from "react-native";
import { mobileFetch } from "../api";
import { colors } from "../theme";

const MODES = ["explain", "ask", "conversation", "test_me", "correct_me"] as const;

export function SenseiScreen() {
  const [mode, setMode] = useState<(typeof MODES)[number]>("explain");
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<any[]>([]);
  const [convId, setConvId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const send = async () => {
    if (!input.trim() || busy) return;
    const text = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setBusy(true);
    try {
      const res = await mobileFetch("/sensei/chat", {
        method: "POST",
        body: JSON.stringify({ mode, message: text, conversation_id: convId }),
      });
      setConvId(res.conversation_id);
      setMessages((prev) => [...prev, res.message]);
    } catch (e: any) {
      setMessages((prev) => [...prev, { role: "assistant", content: `Error: ${e.message}` }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.container}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} style={styles.modeBar} contentContainerStyle={{ gap: 8, paddingHorizontal: 16 }}>
        {MODES.map((m) => (
          <TouchableOpacity
            key={m}
            onPress={() => setMode(m)}
            style={[styles.modeChip, mode === m && styles.modeChipActive]}
          >
            <Text style={[styles.modeText, mode === m && { color: "#fff" }]}>{m.replace("_", " ")}</Text>
          </TouchableOpacity>
        ))}
      </ScrollView>

      <ScrollView style={styles.chat} contentContainerStyle={{ padding: 16, gap: 10 }}>
        {messages.length === 0 ? (
          <Text style={styles.empty}>Ask AI Sensei about GENKI I vocabulary, grammar, or sentences.</Text>
        ) : (
          messages.map((m, i) => (
            <View key={i} style={[styles.bubble, m.role === "user" ? styles.userBubble : styles.aiBubble]}>
              <Text style={m.role === "user" ? { color: "#fff", fontSize: 14 } : { color: colors.charcoal, fontSize: 14 }}>
                {m.content}
              </Text>
              {m.citations?.length > 0 && (
                <Text style={styles.cite}>
                  Sources: {m.citations.map((c: any) => `${c.lesson_title} p.${c.book_page || c.pdf_page}`).join(" · ")}
                </Text>
              )}
            </View>
          ))
        )}
      </ScrollView>

      <View style={styles.inputRow}>
        <TextInput
          value={input}
          onChangeText={setInput}
          placeholder={`Message Sensei (${mode})...`}
          placeholderTextColor={colors.muted}
          style={styles.input}
        />
        <TouchableOpacity onPress={send} disabled={busy} style={styles.sendBtn}>
          <Text style={{ color: "#fff", fontWeight: "600" }}>{busy ? "..." : "Send"}</Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.ivory },
  modeBar: { maxHeight: 54, paddingVertical: 10, borderBottomWidth: 1, borderColor: colors.border, backgroundColor: colors.paper },
  modeChip: { paddingHorizontal: 12, paddingVertical: 6, borderRadius: 8, backgroundColor: colors.sand },
  modeChipActive: { backgroundColor: colors.vermilion },
  modeText: { fontSize: 12, fontWeight: "600", color: colors.charcoal, textTransform: "capitalize" },
  chat: { flex: 1 },
  empty: { textAlign: "center", color: colors.muted, marginTop: 48, fontSize: 14 },
  bubble: { borderRadius: 14, padding: 14, maxWidth: "88%" },
  userBubble: { alignSelf: "flex-end", backgroundColor: colors.charcoal },
  aiBubble: { alignSelf: "flex-start", backgroundColor: colors.paper, borderWidth: 1, borderColor: colors.border },
  cite: { fontSize: 11, color: colors.indigo, marginTop: 8, fontWeight: "500" },
  inputRow: { flexDirection: "row", padding: 12, gap: 8, borderTopWidth: 1, borderColor: colors.border, backgroundColor: colors.paper },
  input: { flex: 1, backgroundColor: colors.ivory, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, borderWidth: 1, borderColor: colors.border },
  sendBtn: { backgroundColor: colors.vermilion, borderRadius: 10, paddingHorizontal: 16, justifyContent: "center" },
});
