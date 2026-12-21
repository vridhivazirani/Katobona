import React, { useEffect, useState } from "react";
import { StyleSheet, Text, TouchableOpacity, View } from "react-native";
import * as Speech from "expo-speech";
import { mobileFetch } from "../api";
import { colors } from "../theme";

export function FlashcardsScreen() {
  const [words, setWords] = useState<any[]>([]);
  const [idx, setIdx] = useState(0);
  const [flipped, setFlipped] = useState(false);

  useEffect(() => {
    mobileFetch("/vocabulary").then((res) => setWords(res.vocabulary || []));
  }, []);

  const word = words[idx];

  const grade = async (isCorrect: boolean) => {
    if (!word) return;
    await mobileFetch("/vocabulary/review", {
      method: "POST",
      body: JSON.stringify({ vocabulary_id: word.id, is_correct: isCorrect, confidence: isCorrect ? 4 : 2, mode: "mobile_flashcards" }),
    });
    setFlipped(false);
    setIdx((prev) => (prev + 1) % Math.max(words.length, 1));
  };

  if (!word) {
    return (
      <View style={styles.container}>
        <Text style={styles.sub}>Loading GENKI I flashcards...</Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <Text style={styles.kicker}>FLASHCARDS &amp; SRS · {idx + 1} / {words.length}</Text>
      <View style={styles.card}>
        <Text style={styles.jp}>{word.japanese_word}</Text>
        {word.kanji_form ? <Text style={styles.kanji}>{word.kanji_form}</Text> : null}
        <TouchableOpacity
          style={styles.audioBtn}
          onPress={() => Speech.speak(word.kana_reading || word.japanese_word, { language: "ja-JP", rate: 0.85 })}
        >
          <Text style={styles.audioText}>Listen (Japanese Audio)</Text>
        </TouchableOpacity>

        {flipped ? (
          <View style={styles.answerBox}>
            <Text style={styles.meaning}>{word.english_meaning}</Text>
            <Text style={styles.sub}>GENKI I p.{word.book_page_label} · {word.romaji}</Text>
          </View>
        ) : (
          <TouchableOpacity style={styles.revealBtn} onPress={() => setFlipped(true)}>
            <Text style={styles.revealText}>Tap to Reveal Meaning</Text>
          </TouchableOpacity>
        )}
      </View>

      {flipped && (
        <View style={styles.actions}>
          <TouchableOpacity style={[styles.actionBtn, { borderColor: colors.vermilion }]} onPress={() => grade(false)}>
            <Text style={{ color: colors.vermilion, fontWeight: "600" }}>Review Again</Text>
          </TouchableOpacity>
          <TouchableOpacity style={[styles.actionBtn, { backgroundColor: colors.vermilion, borderColor: colors.vermilion }]} onPress={() => grade(true)}>
            <Text style={{ color: "#fff", fontWeight: "600" }}>I Knew It</Text>
          </TouchableOpacity>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.ivory, padding: 20, justifyContent: "center", gap: 16 },
  kicker: { fontSize: 11, fontWeight: "700", color: colors.muted, textAlign: "center", letterSpacing: 1 },
  card: { backgroundColor: colors.paper, borderRadius: 18, padding: 28, borderWidth: 1, borderColor: colors.border, alignItems: "center", gap: 10 },
  jp: { fontSize: 36, fontWeight: "700", color: colors.charcoal },
  kanji: { fontSize: 18, color: colors.muted },
  audioBtn: { backgroundColor: colors.sand, paddingHorizontal: 14, paddingVertical: 8, borderRadius: 8, marginTop: 4 },
  audioText: { fontSize: 12, fontWeight: "600", color: colors.charcoal },
  revealBtn: { marginTop: 18, paddingVertical: 12, paddingHorizontal: 24, borderRadius: 10, borderWidth: 1, borderColor: colors.border },
  revealText: { fontSize: 14, fontWeight: "600", color: colors.charcoal },
  answerBox: { marginTop: 16, alignItems: "center", gap: 4, borderTopWidth: 1, borderColor: colors.border, paddingTop: 16, width: "100%" },
  meaning: { fontSize: 22, fontWeight: "700", color: colors.charcoal },
  sub: { fontSize: 12, color: colors.muted, textAlign: "center" },
  actions: { flexDirection: "row", gap: 12 },
  actionBtn: { flex: 1, paddingVertical: 14, borderRadius: 12, borderWidth: 1, alignItems: "center", backgroundColor: colors.paper },
});
