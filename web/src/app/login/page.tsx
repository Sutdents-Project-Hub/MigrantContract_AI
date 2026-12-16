import { redirect } from "next/navigation";
import { BrandMark, Icon } from "../icons";

export default async function Login({ searchParams }: {
  searchParams: Promise<{ error?: string }>;
}) {
  const failed = (await searchParams).error === "1";
  if (!process.env.SITE_PASSWORD) redirect("/");
  return (
    <main className="login">
      <section aria-labelledby="login-title">
        <div className="brand">
          <BrandMark />
          <span>Migrant<span className="brand-light">Contract</span></span>
        </div>
        <h1 id="login-title">Sign in <span lang="zh-TW">登入工作台</span></h1>
        <form action="/login/session" method="post" autoComplete="off">
          <label htmlFor="site-password">Site password · <span lang="zh-TW">網站密碼</span></label>
          <input id="site-password" name="password" type="password" autoComplete="off"
            required maxLength={512} aria-invalid={failed}
            aria-describedby={failed ? "login-error" : undefined} />
          {failed && (
            <p id="login-error" role="alert" className="form-error">
              Sign-in failed. Please check the password.<br />
              <span lang="zh-TW">登入失敗，請確認密碼後再試。</span>
            </p>
          )}
          <button className="button button-primary" type="submit">
            Continue <span lang="zh-TW">進入工作台</span><Icon name="arrowRight" />
          </button>
        </form>
      </section>
    </main>
  );
}
