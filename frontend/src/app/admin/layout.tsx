import AuthGate from "@/components/AuthGate";

export default function Layout({ children }: { children: React.ReactNode }) {
  // Installs the bearer-token interceptor and redirects signed-out visitors.
  // The real access control lives in backend/auth.py.
  return <AuthGate>{children}</AuthGate>;
}
