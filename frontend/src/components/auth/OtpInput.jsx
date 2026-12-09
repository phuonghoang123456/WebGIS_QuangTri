
import { KeyRound } from "lucide-react";

export default function OtpInput({
  value,
  onChange,
  disabled = false,
  id = "otp-code",
}) {
  function handleChange(event) {
    const code = event.target.value
      .replace(/[^0-9]/g, "")
      .slice(0, 6);

    onChange(code);
  }

  return (
    <div className="webgis-auth-field">
      <label htmlFor={id}>
        Mã xác thực OTP
      </label>

      <div className="webgis-auth-input-wrap webgis-otp-input">
        <KeyRound size={20} />

        <input
          id={id}
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          placeholder="000000"
          pattern="[0-9]{6}"
          minLength={6}
          maxLength={6}
          value={value}
          onChange={handleChange}
          disabled={disabled}
          required
        />
      </div>

      <p className="webgis-otp-hint">
        Nhập mã gồm 6 chữ số được gửi đến Gmail.
      </p>
    </div>
  );
}
