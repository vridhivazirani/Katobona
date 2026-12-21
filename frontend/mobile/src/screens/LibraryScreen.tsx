import React, { useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import * as Speech from "expo-speech";
import { mobileFetch } from "../api";
import { colors } from "../theme";

export function LibraryScreen() {
  const [lessons, setLessons] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);

  useEffect(() => {
    mobileFetch("/library/lessons?track=conversation_grammar").then((res) => setLessons(res.lessons || []));
  }, []);

  const openLesson = async (id: string) => {
    const detail = await mobileFetch(`/library/lessons/${id}`);
    setSelected(detail);
  };

  const speak = (jp: string) => {
    Speech.speak(jp, { language: "ja-JP", rate: 0.85 });
  };

  if (selected) {
    return (
      <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
        <TouchableOpacity onPress={() => setSelected(null)}>
          <Text style={styles.back}>← All GENKI I Lessons</Text>
        </TouchableOpacity>
        <Text style={styles.heading}>
          Lesson {selected.lesson.lesson_number}: {selected.lesson.title_en}
        </Text>
        {selected.lesson.book_page_start && (
          <Text style={styles.meta}>
            GENKI I Book pp.{selected.lesson.book_page_start}–{selected.lesson.book_page_end} · {selected.lesson.verification_status}
          </Text>
        )}

        {selected.dialogues.map((d: any) => (
          <View key={d.id} style={styles.card}>
            <Text style={styles.sectionTitle}>Dialogue {d.part_label}: {d.title}</Text>
            {d.lines.map((line: any, idx: number) => (
              <TouchableOpacity key={idx} onPress={() => speak(line.jp)} style={styles.lineBox}>
                <Text style={styles.speaker}>{line.speaker} ({line.speaker_en}) · Tap to listen</Text>
                <Text style={styles.jp}>{line.jp}</Text>
                <Text style={styles.en}>{line.en}</Text>
              </TouchableOpacity>
            ))}
          </View>
        ))}

        {selected.grammar_points.map((g: any) => (
          <View key={g.id} style={styles.card}>
            <Text style={styles.sectionTitle}>{g.grammar_number}. {g.pattern}</Text>
            <Text style={styles.en}>{g.meaning}</Text>
            <Text style={styles.body}>{g.usage_notes}</Text>
          </View>
        ))}
      </ScrollView>
    );
  }

  return (
    <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
      <Text style={styles.heading}>GENKI I Library</Text>
      <Text style={styles.meta}>Third Edition · Grounded in your uploaded textbook PDF</Text>
      {lessons.map((l) => (
        <TouchableOpacity key={l.id} style={styles.card} onPress={() => openLesson(l.id)}>
          <View style={styles.rowBetween}>
            <Text style={styles.kicker}>
              {l.lesson_number === 0 ? "Introduction" : `Lesson ${l.lesson_number}`} · pp.{l.book_page_start}–{l.book_page_end}
            </Text>
            <Text style={styles.badge}>{l.verification_status}</Text>
          </View>
          <Text style={styles.sectionTitle}>{l.title_en}</Text>
          <Text style={styles.meta}>
            {l.counts.vocabulary} vocab · {l.counts.grammar} grammar · Mastery {l.progress.mastery_score}%
          </Text>
        </TouchableOpacity>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  scroll: { flex: 1, backgroundColor: colors.ivory },
  content: { padding: 18, gap: 12, paddingBottom: 32 },
  back: { color: colors.vermilion, fontWeight: "600", fontSize: 13, marginBottom: 4 },
  heading: { fontSize: 24, fontWeight: "700", color: colors.charcoal },
  meta: { fontSize: 12, color: colors.muted },
  kicker: { fontSize: 11, fontWeight: "700", color: colors.vermilion },
  badge: { fontSize: 11, color: colors.matcha, fontWeight: "600" },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  card: { backgroundColor: colors.paper, borderRadius: 14, padding: 16, borderWidth: 1, borderColor: colors.border, gap: 6 },
  sectionTitle: { fontSize: 16, fontWeight: "700", color: colors.charcoal },
  lineBox: { backgroundColor: colors.ivory, borderRadius: 10, padding: 12, gap: 3, marginTop: 6 },
  speaker: { fontSize: 11, color: colors.vermilion, fontWeight: "600" },
  jp: { fontSize: 16, color: colors.charcoal, fontWeight: "500" },
  en: { fontSize: 13, color: colors.muted },
  body: { fontSize: 13, color: colors.charcoal, lineHeight: 19 },
});
