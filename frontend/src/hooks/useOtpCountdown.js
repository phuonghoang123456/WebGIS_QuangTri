
import { useEffect, useState } from "react";

export function formatCountdown(seconds) {
  const value = Math.max(0, seconds);

  const minutes = Math.floor(value / 60);

  const remaining = value % 60;

  return (
    String(minutes).padStart(2, "0") +
    ":" +
    String(remaining).padStart(2, "0")
  );
}

export default function useOtpCountdown() {
  const [expiresAt, setExpiresAt] = useState(0);

  const [resendAt, setResendAt] = useState(0);

  const [now, setNow] = useState(Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => {
      setNow(Date.now());
    }, 1000);

    return () => {
      window.clearInterval(timer);
    };
  }, []);

  function start(data) {
    const current = Date.now();

    const expiresIn = Number(data.expires_in ?? 300);

    const resendAfter = Number(data.resend_after ?? 60);

    setNow(current);

    setExpiresAt(
      current + Math.max(0, expiresIn) * 1000
    );

    setResendAt(
      current + Math.max(0, resendAfter) * 1000
    );
  }

  function reset() {
    setExpiresAt(0);
    setResendAt(0);
    setNow(Date.now());
  }

  const remaining = Math.max(
    0,
    Math.ceil((expiresAt - now) / 1000)
  );

  const resendRemaining = Math.max(
    0,
    Math.ceil((resendAt - now) / 1000)
  );

  return {
    remaining,
    resendRemaining,
    expired: remaining === 0,
    canResend: resendRemaining === 0,
    start,
    reset,
  };
}
