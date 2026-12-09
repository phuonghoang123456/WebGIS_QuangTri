
import { useState } from "react";

import {
  Link,
  useNavigate,
} from "react-router-dom";

import {
  ArrowLeft,
  Leaf,
  Mail,
  ShieldCheck,
  LockKeyhole,
  Eye,
  EyeOff,
  Clock,
  RefreshCw,
} from "lucide-react";

import api from "../services/api";

import OtpInput from "../components/auth/OtpInput";

import useOtpCountdown, {
  formatCountdown,
} from "../hooks/useOtpCountdown";

import "./AuthPages.css";
import "./OtpPages.css";


export default function ForgotPassword() {

  const navigate = useNavigate();

  const [step, setStep] = useState(1);

  const [email, setEmail] = useState("");

  const [challengeId, setChallengeId] = useState("");

  const [previousChallengeId, setPreviousChallengeId] =
    useState("");

  const [otp, setOtp] = useState("");

  const [newPassword, setNewPassword] = useState("");

  const [confirmPassword, setConfirmPassword] =
    useState("");

  const [showPassword, setShowPassword] =
    useState(false);

  const [showConfirm, setShowConfirm] =
    useState(false);

  const [busy, setBusy] = useState(false);

  const [message, setMessage] = useState("");

  const [error, setError] = useState("");

  const countdown = useOtpCountdown();


  // ==========================================
  // REQUEST PASSWORD RESET OTP
  // ==========================================

  async function sendOtp() {

    if (busy) return;

    setError("");
    setMessage("");

    const normalizedEmail =
      email.trim().toLowerCase();

    const gmailPattern =
      /^[a-z0-9]+(?:\.[a-z0-9]+)*(?:\+[a-z0-9._-]+)?@gmail\.com$/;

    if (!gmailPattern.test(normalizedEmail)) {

      setError(
        "Vui lòng nhập địa chỉ Gmail hợp lệ."
      );

      return;
    }

    setBusy(true);

    try {

      const { data } = await api.post(

        "/api/auth/forgot-password",

        {
          email: normalizedEmail,
        },

        {
          timeout: 120000,
        }

      );

      if (!data.challenge_id) {

        throw new Error(
          "Backend không trả về challenge_id."
        );

      }

      // Keep the previous challenge in case
      // a resend request was rate limited.

      setPreviousChallengeId(
        challengeId && !countdown.expired
          ? challengeId
          : ""
      );

      setChallengeId(data.challenge_id);

      setEmail(normalizedEmail);

      setOtp("");

      countdown.start(data);

      // Automatically display the OTP form.

      setStep(2);

      setMessage(

        data.message ||

        "Nếu tài khoản đủ điều kiện, mã OTP " +
        "sẽ được gửi đến Gmail của bạn."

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


  // ==========================================
  // RESET PASSWORD USING OTP
  // ==========================================

  async function resetPassword() {

    if (busy) return;

    setError("");
    setMessage("");

    if (!challengeId) {

      setError(
        "Vui lòng yêu cầu mã OTP trước."
      );

      return;
    }

    if (!/^[0-9]{6}$/.test(otp)) {

      setError(
        "Vui lòng nhập mã OTP gồm 6 chữ số."
      );

      return;
    }

    if (countdown.expired) {

      setError(
        "Mã OTP đã hết hạn. Vui lòng gửi lại mã."
      );

      return;
    }

    if (
      newPassword.length < 12 ||
      newPassword.length > 128
    ) {

      setError(
        "Mật khẩu mới phải có 12-128 ký tự."
      );

      return;
    }

    if (newPassword !== confirmPassword) {

      setError(
        "Mật khẩu xác nhận không khớp."
      );

      return;
    }

    setBusy(true);

    try {

      await api.post(

        "/api/auth/reset-password",

        {

          email: email.trim().toLowerCase(),

          challenge_id: challengeId,

          otp,

          new_password: newPassword,

        },

        {
          timeout: 120000,
        }

      );

      // Clear sensitive information.

      setOtp("");

      setNewPassword("");

      setConfirmPassword("");

      setChallengeId("");

      setPreviousChallengeId("");

      countdown.reset();

      // Return to login after success.

      navigate("/login", {

        replace: true,

        state: {
          passwordReset: true,
        },

      });

    } catch (err) {

      setError(

        err.response?.data?.message ||

        err.message ||

        "Không thể đặt lại mật khẩu."

      );

    } finally {

      setBusy(false);

    }
  }


  // ==========================================
  // FORM SUBMIT
  // ==========================================

  async function submit(event) {

    event.preventDefault();

    if (step === 1) {

      await sendOtp();

    } else {

      await resetPassword();

    }
  }


  // ==========================================
  // RETURN TO EMAIL INPUT
  // ==========================================

  function changeEmail() {

    setStep(1);

    setChallengeId("");

    setPreviousChallengeId("");

    setOtp("");

    setNewPassword("");

    setConfirmPassword("");

    setError("");

    setMessage("");

    countdown.reset();

  }


  // ==========================================
  // USER INTERFACE
  // ==========================================

  return (

    <main className="webgis-recovery">

      <section
        className="webgis-recovery-card"
        aria-labelledby="forgot-title"
      >

        {/* BRAND */}

        <div className="webgis-recovery-brand">

          <Leaf size={25} />

          <strong>
            WebGIS Quảng Trị
          </strong>

        </div>


        <div className="webgis-auth-welcome">

          <ShieldCheck size={16} />

          KHÔI PHỤC TÀI KHOẢN

        </div>


        {/* TITLE */}

        <h1 id="forgot-title">

          {step === 1

            ? "Quên mật khẩu?"

            : "Đặt lại mật khẩu"}

        </h1>


        <p>

          {step === 1

            ? "Nhập địa chỉ Gmail đã đăng ký. Hệ thống sẽ gửi mã xác thực OTP để khôi phục mật khẩu nếu tài khoản đủ điều kiện."

            : "Nhập mã OTP nhận được qua Gmail và thiết lập mật khẩu mới cho tài khoản của bạn."}

        </p>


        {/* FORM */}

        <form
          className="webgis-auth-form"
          onSubmit={submit}
        >

          {message && (

            <div
              className="webgis-auth-alert success"
              role="status"
            >

              {message}

            </div>

          )}


          {error && (

            <div
              className="webgis-auth-alert error"
              role="alert"
            >

              {error}

            </div>

          )}


          {/* STEP 1 - EMAIL */}

          {step === 1 ? (

            <>

              <div className="webgis-auth-field">

                <label htmlFor="recovery-email">

                  Gmail đăng ký

                </label>


                <div className="webgis-auth-input-wrap">

                  <Mail size={19} />

                  <input

                    id="recovery-email"

                    type="email"

                    autoComplete="email"

                    maxLength={254}

                    placeholder="example@gmail.com"

                    value={email}

                    onChange={(event) =>
                      setEmail(event.target.value)
                    }

                    disabled={busy}

                    required

                  />

                </div>

              </div>


              <button

                type="submit"

                className="webgis-auth-submit"

                disabled={busy}

              >

                {busy

                  ? "Đang gửi mã OTP..."

                  : "Gửi mã xác thực OTP"}

              </button>

            </>

          ) : (

            <>

              {/* EMAIL INFORMATION */}

              <div className="webgis-otp-email">

                <Mail size={24} />

                <div>

                  <span>
                    Gmail nhận mã xác thực
                  </span>

                  <strong>
                    {email}
                  </strong>

                </div>

              </div>


              {/* OTP INPUT */}

              <OtpInput

                id="password-reset-otp"

                value={otp}

                onChange={setOtp}

                disabled={busy}

              />


              {/* OTP COUNTDOWN */}

              <div

                className={
                  "webgis-otp-countdown " +
                  (countdown.expired ? "expired" : "")
                }

              >

                <Clock size={17} />

                {countdown.expired

                  ? "Mã OTP đã hết hạn"

                  : `Mã có hiệu lực tối đa ${
                      formatCountdown(countdown.remaining)
                    }`}

              </div>


              {/* NEW PASSWORD */}

              <div className="webgis-auth-field">

                <label htmlFor="new-password">

                  Mật khẩu mới

                </label>


                <div className="webgis-auth-input-wrap">

                  <LockKeyhole size={19} />

                  <input

                    id="new-password"

                    type={
                      showPassword
                        ? "text"
                        : "password"
                    }

                    autoComplete="new-password"

                    placeholder="Tối thiểu 12 ký tự"

                    minLength={12}

                    maxLength={128}

                    value={newPassword}

                    onChange={(event) =>
                      setNewPassword(event.target.value)
                    }

                    disabled={busy}

                    required

                  />


                  <button

                    type="button"

                    className="webgis-auth-eye"

                    aria-label={
                      showPassword
                        ? "Ẩn mật khẩu"
                        : "Hiện mật khẩu"
                    }

                    onClick={() =>
                      setShowPassword(!showPassword)
                    }

                  >

                    {showPassword

                      ? <EyeOff size={19} />

                      : <Eye size={19} />}

                  </button>

                </div>

              </div>


              {/* CONFIRM PASSWORD */}

              <div className="webgis-auth-field">

                <label htmlFor="confirm-password">

                  Xác nhận mật khẩu mới

                </label>


                <div className="webgis-auth-input-wrap">

                  <LockKeyhole size={19} />

                  <input

                    id="confirm-password"

                    type={
                      showConfirm
                        ? "text"
                        : "password"
                    }

                    autoComplete="new-password"

                    placeholder="Nhập lại mật khẩu mới"

                    minLength={12}

                    maxLength={128}

                    value={confirmPassword}

                    onChange={(event) =>
                      setConfirmPassword(event.target.value)
                    }

                    disabled={busy}

                    required

                  />


                  <button

                    type="button"

                    className="webgis-auth-eye"

                    aria-label={
                      showConfirm
                        ? "Ẩn mật khẩu"
                        : "Hiện mật khẩu"
                    }

                    onClick={() =>
                      setShowConfirm(!showConfirm)
                    }

                  >

                    {showConfirm

                      ? <EyeOff size={19} />

                      : <Eye size={19} />}

                  </button>

                </div>

              </div>


              {/* SUBMIT RESET */}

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

                  : "Xác nhận đổi mật khẩu"}

              </button>


              {/* RESEND OTP */}

              <div className="webgis-otp-resend">

                <span>
                  Chưa nhận được mã?
                </span>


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

                    : `Gửi lại sau ${
                        countdown.resendRemaining
                      }s`}

                </button>

              </div>


              {/* FALLBACK FOR PREVIOUS OTP */}

              {previousChallengeId && (

                <button

                  type="button"

                  className="webgis-otp-back"

                  disabled={busy}

                  onClick={() => {

                    setChallengeId(
                      previousChallengeId
                    );

                    setPreviousChallengeId("");

                    setError("");

                    setMessage(
                      "Đang sử dụng yêu cầu OTP trước đó. " +
                      "Mã chỉ hợp lệ nếu chưa hết hạn " +
                      "và chưa bị thay thế."
                    );

                  }}

                >

                  Sử dụng mã OTP trước đó

                </button>

              )}


              {/* CHANGE EMAIL */}

              <button

                type="button"

                className="webgis-otp-back"

                onClick={changeEmail}

                disabled={busy}

              >

                <ArrowLeft size={17} />

                Thay đổi địa chỉ Gmail

              </button>

            </>

          )}

        </form>


        {/* GOOGLE ACCOUNT NOTICE */}

        {step === 1 && (

          <p className="webgis-recovery-hint">

            Tài khoản chỉ đăng nhập bằng Google:
            hãy khôi phục tài khoản qua Google,
            sau đó sử dụng nút Đăng nhập bằng Google.

          </p>

        )}


        {/* BACK TO LOGIN */}

        <Link

          className="webgis-recovery-back"

          to="/login"

        >

          <ArrowLeft size={16} />

          Quay lại đăng nhập

        </Link>

      </section>

    </main>

  );

}
