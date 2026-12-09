
import { useState } from "react";

import {
  Link,
  useNavigate,
  useLocation,
} from "react-router-dom";

import {
  Leaf,
  Mail,
  LockKeyhole,
  ShieldCheck,
  ArrowLeft,
  Clock,
  RefreshCw,
  Eye,
  EyeOff,
} from "lucide-react";

import api from "../services/api";

import OtpInput from "../components/auth/OtpInput";

import useOtpCountdown, {
  formatCountdown,
} from "../hooks/useOtpCountdown";

import "./AuthPages.css";
import "./OtpPages.css";


export default function VerifyEmail() {
  const navigate = useNavigate();

  const location = useLocation();

  const [email, setEmail] = useState(
    location.state?.email || ""
  );

  const [password, setPassword] = useState("");

  const [showPassword, setShowPassword] = useState(false);

  const [otp, setOtp] = useState("");

  const [challengeId, setChallengeId] = useState("");

  const [step, setStep] = useState(1);

  const [error, setError] = useState("");

  const [success, setSuccess] = useState("");

  const [busy, setBusy] = useState(false);

  const countdown = useOtpCountdown();


  async function sendOtp() {
    if (busy) return;

    setError("");
    setSuccess("");

    if (!email.trim() || !password) {
      setError("Vui lòng nhập Gmail và mật khẩu.");
      return;
    }

    setBusy(true);

    try {
      const response = await api.post(

        "/api/auth/verify-email/request-otp",

        {
          email: email.trim().toLowerCase(),
          password,
        },

        { timeout: 120000 }

      );

      if (!response.data.challenge_id) {
        throw new Error(
          "Không nhận được yêu cầu xác minh."
        );
      }

      setChallengeId(response.data.challenge_id);

      setOtp("");

      countdown.start(response.data);

      setStep(2);

      setSuccess(
        "Mã OTP đã được gửi đến Gmail của bạn."
      );

    } catch (err) {
      setError(
        err.response?.data?.message ||
        err.message ||
        "Không thể gửi mã OTP."
      );

    } finally {
      setBusy(false);
    }
  }


  async function verifyEmail() {
    if (busy) return;

    setError("");
    setSuccess("");

    if (
      !challengeId ||
      !/^[0-9]{6}$/.test(otp)
    ) {
      setError("Vui lòng nhập mã OTP hợp lệ.");
      return;
    }

    if (countdown.expired) {
      setError("Mã OTP đã hết hạn.");
      return;
    }

    setBusy(true);

    try {
      await api.post(

        "/api/auth/verify-email",

        {
          email: email.trim().toLowerCase(),
          password,
          challenge_id: challengeId,
          otp,
        },

        { timeout: 120000 }

      );

      setPassword("");

      setOtp("");

      setChallengeId("");

      countdown.reset();

      navigate("/login", {
        replace: true,

        state: {
          verified: true,
        },
      });

    } catch (err) {
      setError(
        err.response?.data?.message ||
        err.message ||
        "Xác minh Gmail thất bại."
      );

    } finally {
      setBusy(false);
    }
  }


  async function submit(event) {
    event.preventDefault();

    if (step === 1) {
      await sendOtp();
    } else {
      await verifyEmail();
    }
  }


  function backToInformation() {
    setStep(1);

    setOtp("");

    setChallengeId("");

    setError("");

    setSuccess("");

    countdown.reset();
  }


  return (
    <main className="webgis-recovery">

      <section className="webgis-recovery-card">

        <div className="webgis-recovery-brand">
          <Leaf size={28} />
          <strong>WebGIS Quảng Trị</strong>
        </div>

        <div className="webgis-otp-icon">
          <ShieldCheck size={32} />
        </div>

        <h1>Xác minh Gmail</h1>

        <p>
          Xác minh quyền sở hữu Gmail để tiếp tục
          sử dụng tài khoản WebGIS hiện tại.
          Dữ liệu và lịch sử phân tích được giữ nguyên.
        </p>


        <form
          className="webgis-auth-form"
          onSubmit={submit}
        >

          {error && (
            <div
              className="webgis-auth-alert error"
              role="alert"
            >
              {error}
            </div>
          )}

          {success && (
            <div
              className="webgis-auth-alert success"
              role="status"
            >
              {success}
            </div>
          )}


          {step === 1 ? (

            <>

              <div className="webgis-auth-field">

                <label htmlFor="verify-email">
                  Địa chỉ Gmail
                </label>

                <div className="webgis-auth-input-wrap">

                  <Mail size={19} />

                  <input
                    id="verify-email"
                    type="email"
                    autoComplete="email"
                    placeholder="Nhập Gmail đã đăng ký"
                    value={email}
                    onChange={(event) =>
                      setEmail(event.target.value)
                    }
                    disabled={busy}
                    required
                  />

                </div>

              </div>


              <div className="webgis-auth-field">

                <label htmlFor="verify-password">
                  Mật khẩu hiện tại
                </label>

                <div className="webgis-auth-input-wrap">

                  <LockKeyhole size={19} />

                  <input
                    id="verify-password"
                    type={
                      showPassword ? "text" : "password"
                    }
                    autoComplete="current-password"
                    placeholder="Nhập mật khẩu hiện tại"
                    value={password}
                    maxLength={128}
                    onChange={(event) =>
                      setPassword(event.target.value)
                    }
                    disabled={busy}
                    required
                  />

                  <button
                    type="button"
                    className="webgis-auth-eye"
                    onClick={() =>
                      setShowPassword(!showPassword)
                    }
                    aria-label={
                      showPassword
                        ? "Ẩn mật khẩu"
                        : "Hiện mật khẩu"
                    }
                  >

                    {showPassword
                      ? <EyeOff size={19} />
                      : <Eye size={19} />}

                  </button>

                </div>

              </div>


              <button
                type="submit"
                className="webgis-auth-submit"
                disabled={busy}
              >

                {busy
                  ? "Đang gửi OTP..."
                  : "Gửi mã xác thực"}

              </button>

            </>

          ) : (

            <>

              <div className="webgis-otp-email">

                <Mail size={24} />

                <div>
                  <span>Mã xác thực được gửi đến</span>
                  <strong>{email}</strong>
                </div>

              </div>


              <OtpInput
                value={otp}
                onChange={setOtp}
                disabled={busy}
                id="existing-user-otp"
              />


              <div
                className={
                  "webgis-otp-countdown " +
                  (countdown.expired ? "expired" : "")
                }
              >

                <Clock size={17} />

                {countdown.expired
                  ? "Mã OTP đã hết hạn"
                  : `Mã có hiệu lực trong ${
                      formatCountdown(countdown.remaining)
                    }`}

              </div>


              <button
                type="submit"
                className="webgis-auth-submit"
                disabled={
                  busy ||
                  otp.length !== 6 ||
                  countdown.expired
                }
              >

                {busy
                  ? "Đang xác minh..."
                  : "Xác minh Gmail"}

              </button>


              <div className="webgis-otp-resend">

                <span>Chưa nhận được mã?</span>

                <button
                  type="button"
                  onClick={sendOtp}
                  disabled={
                    busy || !countdown.canResend
                  }
                >

                  <RefreshCw size={15} />

                  {countdown.canResend
                    ? "Gửi lại OTP"
                    : `Gửi lại sau ${countdown.resendRemaining}s`}

                </button>

              </div>


              <button
                type="button"
                className="webgis-otp-back"
                onClick={backToInformation}
                disabled={busy}
              >

                <ArrowLeft size={17} />

                Thay đổi thông tin

              </button>

            </>

          )}

          <Link
            to="/login"
            className="webgis-recovery-back"
          >

            <ArrowLeft size={17} />

            Quay lại đăng nhập

          </Link>

        </form>

      </section>

    </main>
  );
}
