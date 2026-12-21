import React, { useEffect, useState } from "react";
import { ActivityIndicator, RefreshControl, ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { mobileFetch } from "../api";
import { colors } from "../theme";

export function DashboardScreen({ onNavigate }: { onNavigate: (tab: string) => void }) {
  const [data, setData] = useState<any>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = async () => {
    setRefreshing(true);
    try {
      setData(await mobileFetch("/dashboard"));
    } finally {
      setRefreshing(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  if (!data) {
    return (
      <View style={styles.center}>
        <ActivityIndicator color={colors.vermilion} />
      </View>
    );
  }

  return (
    <ScrollView
      style={styles.scroll}
      contentContainerStyle={styles.content}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={load} />}
    >
      <Text style={styles.kicker}>{data.current_level} · GENKI I</Text>
      <Text style={styles.heading}>Welcome, {data.welcome_name}</Text>

      {data.current_lesson && (
        <View style={styles.hero}>
          <Text style={styles.heroLabel}>CURRENT LESSON</Text>
          <Text style={styles.heroTitle}>
            Lesson {data.current_lesson.lesson_number}: {data.current_lesson.title_en}
          </Text>
          <Text style={styles.heroSub}>
            Completion {data.current_lesson.completion_percent}% · Mastery {data.current_lesson.mastery_score}%
          </Text>
          <TouchableOpacity style={styles.cta} onPress={() => onNavigate("library")}>
            <Text style={styles.ctaText}>Continue Learning →</Text>
          </TouchableOpacity>
        </View>
      )}

      <View style={styles.row}>
        <View style={styles.statCard}>
          <Text style={styles.statLabel}>Daily Goal</Text>
          <Text style={styles.statVal}>{data.today_study_minutes}/{data.daily_goal_minutes}m</Text>
        </View>
        <View style={styles.statCard}>
          <Text style={styles.statLabel}>Streak</Text>
          <Text style={styles.statVal}>{data.learning_streak_days} days</Text>
        </View>
      </View>

      <View style={styles.row}>
        <View style={styles.statCard}>
          <Text style={styles.statLabel}>Vocab Learned</Text>
          <Text style={styles.statVal}>{data.vocabulary_learned}</Text>
        </View>
        <View style={styles.statCard}>
          <Text style={styles.statLabel}>Revisions Due</Text>
          <Text style={[styles.statVal, { color: colors.vermilion }]}>{data.due_revisions_count}</Text>
        </View>
      </View>

      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Daily Study Plan</Text>
        {data.daily_plan_blocks.map((b: any) => (
          <View key={b.key} style={styles.planRow}>
            <View style={styles.minBadge}>
              <Text style={styles.minText}>{b.minutes}m</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.planTitle}>{b.title}</Text>
              <Text style={styles.planSub}>{b.subtitle}</Text>
            </View>
          </View>
        ))}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, justifyContent: "center", alignItems: "center", backgroundColor: colors.ivory },
  scroll: { flex: 1, backgroundColor: colors.ivory },
  content: { padding: 18, gap: 14, paddingBottom: 32 },
  kicker: { fontSize: 11, fontWeight: "700", color: colors.vermilion, letterSpacing: 1 },
  heading: { fontSize: 26, fontWeight: "700", color: colors.charcoal },
  hero: { backgroundColor: colors.paper, borderRadius: 14, padding: 18, borderWidth: 1, borderColor: colors.border, gap: 6 },
  heroLabel: { fontSize: 11, fontWeight: "600", color: colors.muted },
  heroTitle: { fontSize: 19, fontWeight: "700", color: colors.charcoal },
  heroSub: { fontSize: 12, color: colors.muted },
  cta: { backgroundColor: colors.vermilion, borderRadius: 10, paddingVertical: 12, alignItems: "center", marginTop: 8 },
  ctaText: { color: "#fff", fontWeight: "600", fontSize: 14 },
  row: { flexDirection: "row", gap: 12 },
  statCard: { flex: 1, backgroundColor: colors.paper, borderRadius: 12, padding: 14, borderWidth: 1, borderColor: colors.border },
  statLabel: { fontSize: 12, color: colors.muted },
  statVal: { fontSize: 20, fontWeight: "700", color: colors.charcoal, marginTop: 4 },
  card: { backgroundColor: colors.paper, borderRadius: 14, padding: 16, borderWidth: 1, borderColor: colors.border, gap: 12 },
  sectionTitle: { fontSize: 16, fontWeight: "700", color: colors.charcoal },
  planRow: { flexDirection: "row", alignItems: "center", gap: 12 },
  minBadge: { backgroundColor: colors.sand, borderRadius: 8, paddingHorizontal: 10, paddingVertical: 6 },
  minText: { fontSize: 12, fontWeight: "700", color: colors.charcoal },
  planTitle: { fontSize: 14, fontWeight: "600", color: colors.charcoal },
  planSub: { fontSize: 12, color: colors.muted },
});
