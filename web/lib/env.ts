export const env = {
  supabaseUrl: process.env.NEXT_PUBLIC_SUPABASE_URL ?? "",
  supabaseAnonKey: process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ?? "",
  apiBaseUrl: process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1",
  siteUrl: process.env.NEXT_PUBLIC_SITE_URL ?? "http://localhost:3000",
  /** 로컬 데모 모드: Supabase 로그인 없이 데모 사용자로 둘러본다(API도 AUTH_MODE=demo여야 한다). */
  demoMode: process.env.NEXT_PUBLIC_DEMO_MODE === "1",
};

export const SERVICE_NAME = "re:portory";
