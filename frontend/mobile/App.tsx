import React, { useEffect, useState } from "react";
import { SafeAreaView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { StatusBar } from "expo-status-bar";
import { getToken, mobileFetch, setToken } from "./src/api";
import { AuthScreen } from "./src/screens/AuthScreen";
import { DashboardScreen } from "./src/screens/DashboardScreen";
import { FlashcardsScreen } from "./src/screens/FlashcardsScreen";
import { LibraryScreen } from "./src/screens/LibraryScreen";
import { ProgressScreen } from "./src/screens/ProgressScreen";
import { SenseiScreen } from "./src/screens/SenseiScreen";
import { colors } from "./src/theme";

const TABS = [
  { key: "home", label: "Home" },
  { key: "library", label: "GENKI" },
  { key: "review", label: "Flashcards" },
  { key: "sensei", label: "Sensei" },
  { key: "progress", label: "Progress" },
] as const;

export default function App() {
  const [user, setUser] = useState<any>(null);
  const [ready, setReady] = useState(false);
  const [tab, setTab] = useState<string>("home");

  useEffect(() => {
    (async () => {
      const token = await getToken();
      if (token) {
        try {
          setUser(await mobileFetch("/auth/me"));
        } catch {
          await setToken(null);
        }
      }
      setReady(true);
    })();
  }, []);

  const handleLogout = async () => {
    try {
      await mobileFetch("/auth/logout", { method: "POST" });
    } catch {}
    await setToken(null);
    setUser(null);
  };

  if (!ready) return null;
  if (!user) return <AuthScreen onAuthenticated={setUser} />;

  return (
    <SafeAreaView style={styles.root}>
      <StatusBar style="dark" />
      <View style={styles.screen}>
        {tab === "home" && <DashboardScreen onNavigate={setTab} />}
        {tab === "library" && <LibraryScreen />}
        {tab === "review" && <FlashcardsScreen />}
        {tab === "sensei" && <SenseiScreen />}
        {tab === "progress" && <ProgressScreen onLogout={handleLogout} />}
      </View>

      <View style={styles.tabBar}>
        {TABS.map((t) => {
          const active = tab === t.key;
          return (
            <TouchableOpacity key={t.key} style={styles.tabItem} onPress={() => setTab(t.key)}>
              <Text style={[styles.tabLabel, active && styles.tabLabelActive]}>{t.label}</Text>
            </TouchableOpacity>
          );
        })}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.ivory },
  screen: { flex: 1 },
  tabBar: {
    flexDirection: "row",
    backgroundColor: colors.paper,
    borderTopWidth: 1,
    borderColor: colors.border,
    paddingVertical: 10,
  },
  tabItem: { flex: 1, alignItems: "center", justifyContent: "center" },
  tabLabel: { fontSize: 12, fontWeight: "500", color: colors.muted },
  tabLabelActive: { color: colors.vermilion, fontWeight: "700" },
});
