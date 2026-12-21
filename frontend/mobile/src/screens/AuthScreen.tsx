import React, { useState } from "react";
import { Alert, StyleSheet, Text, TextInput, TouchableOpacity, View } from "react-native";
import { mobileFetch, setToken } from "../api";
import { colors } from "../theme";

export function AuthScreen({ onAuthenticated }: { onAuthenticated: (user: any) => void }) {
  const [isRegister, setIsRegister] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async () => {
    setBusy(true);
    try {
      const path = isRegister ? "/auth/register" : "/auth/login";
      const body = isRegister ? { full_name: fullName, email, password } : { email, password };
      const res = await mobileFetch(path, { method: "POST", auth: false, body: JSON.stringify(body) });
      await setToken(res.access_token);
      onAuthenticated(res.user);
    } catch (e: any) {
      Alert.alert("Authentication", e.message || "Could not authenticate.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <View style={styles.container}>
      <View style={styles.logo}>
        <Text style={styles.logoText}>言</Text>
      </View>
      <Text style={styles.title}>Kotoba AI</Text>
      <Text style={styles.subtitle}>Personal Japanese Teacher · GENKI I</Text>

      <View style={styles.card}>
        {isRegister && (
          <TextInput
            placeholder="Full Name"
            value={fullName}
            onChangeText={setFullName}
            style={styles.input}
            placeholderTextColor={colors.muted}
          />
        )}
        <TextInput
          placeholder="Email"
          autoCapitalize="none"
          keyboardType="email-address"
          value={email}
          onChangeText={setEmail}
          style={styles.input}
          placeholderTextColor={colors.muted}
        />
        <TextInput
          placeholder="Password"
          secureTextEntry
          value={password}
          onChangeText={setPassword}
          style={styles.input}
          placeholderTextColor={colors.muted}
        />
        <TouchableOpacity style={styles.primaryBtn} onPress={submit} disabled={busy}>
          <Text style={styles.primaryBtnText}>{busy ? "Please wait..." : isRegister ? "Create Account" : "Sign In"}</Text>
        </TouchableOpacity>
        <TouchableOpacity onPress={() => setIsRegister(!isRegister)} style={styles.linkBtn}>
          <Text style={styles.linkText}>
            {isRegister ? "Already have an account? Sign In" : "New learner? Create Account"}
          </Text>
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.ivory, justifyContent: "center", padding: 24 },
  logo: {
    width: 52, height: 52, borderRadius: 14, backgroundColor: colors.vermilion,
    alignSelf: "center", alignItems: "center", justifyContent: "center", marginBottom: 12,
  },
  logoText: { color: "#fff", fontSize: 26, fontWeight: "700" },
  title: { fontSize: 28, fontWeight: "700", color: colors.charcoal, textAlign: "center" },
  subtitle: { fontSize: 13, color: colors.muted, textAlign: "center", marginBottom: 24, marginTop: 4 },
  card: { backgroundColor: colors.paper, borderRadius: 16, padding: 20, borderWidth: 1, borderColor: colors.border, gap: 12 },
  input: {
    backgroundColor: colors.ivory, borderWidth: 1, borderColor: colors.border,
    borderRadius: 10, paddingHorizontal: 14, paddingVertical: 12, fontSize: 15, color: colors.charcoal,
  },
  primaryBtn: { backgroundColor: colors.vermilion, borderRadius: 10, paddingVertical: 14, alignItems: "center", marginTop: 6 },
  primaryBtnText: { color: "#fff", fontWeight: "600", fontSize: 15 },
  linkBtn: { paddingVertical: 8, alignItems: "center" },
  linkText: { color: colors.vermilion, fontSize: 13, fontWeight: "500" },
});
