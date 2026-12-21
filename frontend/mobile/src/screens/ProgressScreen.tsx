import React, { useEffect, useState } from "react";
import { Alert, ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import * as Notifications from "expo-notifications";
import { mobileFetch } from "../api";
import { colors } from "../theme";

export function ProgressScreen({ onLogout }: { onLogout: () => void }) {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    mobileFetch("/analytics").then(setData).catch(() => {});
  }, []);

  const scheduleRevisionReminder = async () => {
    try {
      const { status } = await Notifications.requestPermissionsAsync();
      if (status !== "granted") {
        Alert.alert("Notifications", "Enable notification permissions to receive daily Japanese revision reminders.");
        return;
      }
      await Notifications.scheduleNotificationAsync({
        content: {
          title: "Kotoba AI — Smart Revision",
          body: "Your GENKI I spaced-repetition flashcards are ready for today's review.",
        },
        trigger: { seconds: 3600, repeats: false } as any,
      });
      Alert.alert("Scheduled", "Revision notification scheduled in 1 hour.");
    } catch {
      Alert.alert("Notifications", "Revision notifications require a physical iOS/Android device or simulator.");
    }
  };

  return (
    <ScrollView style={styles.scroll} contentContainerStyle={styles.content}>
      <Text style={styles.heading}>Progress &amp; Analytics</Text>
      {data && (
        <>
          <View style={styles.card}>
            <Text style={styles.label}>Overall Curriculum Progress</Text>
            <Text style={styles.big}>{data.overall_curriculum_progress}%</Text>
            <Text style={styles.sub}>
              Vocab recall: {data.vocabulary_recall_rate ?? "—"}% · Grammar accuracy: {data.grammar_accuracy ?? "—"}%
            </Text>
          </View>
          <View style={styles.card}>
            <Text style={styles.sectionTitle}>Recommendations</Text>
            {data.recommendations.map((r: string, i: number) => (
              <Text key={i} style={styles.rec}>• {r}</Text>
            ))}
          </View>
        </>
      )}

      <TouchableOpacity style={styles.secondaryBtn} onPress={scheduleRevisionReminder}>
        <Text style={styles.secondaryText}>Enable Daily Revision Notification</Text>
      </TouchableOpacity>
      <TouchableOpacity style={styles.logoutBtn} onPress={onLogout}>
        <Text style={{ color: colors.vermilion, fontWeight: "600" }}>Log Out</Text>
      </TouchableOpacity>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  scroll: { flex: 1, backgroundColor: colors.ivory },
  content: { padding: 18, gap: 14 },
  heading: { fontSize: 24, fontWeight: "700", color: colors.charcoal },
  card: { backgroundColor: colors.paper, borderRadius: 14, padding: 16, borderWidth: 1, borderColor: colors.border, gap: 6 },
  label: { fontSize: 12, color: colors.muted },
  big: { fontSize: 32, fontWeight: "700", color: colors.charcoal },
  sub: { fontSize: 12, color: colors.muted },
  sectionTitle: { fontSize: 16, fontWeight: "700", color: colors.charcoal },
  rec: { fontSize: 13, color: colors.charcoal, lineHeight: 20 },
  secondaryBtn: { backgroundColor: colors.paper, borderWidth: 1, borderColor: colors.border, borderRadius: 12, padding: 14, alignItems: "center" },
  secondaryText: { fontWeight: "600", color: colors.charcoal },
  logoutBtn: { padding: 14, alignItems: "center" },
});
