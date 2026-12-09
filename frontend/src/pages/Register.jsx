
import { useState } from "react";

import {
  Link,
  Navigate,
  useNavigate,
} from "react-router-dom";

import {
  ArrowRight,
  ArrowLeft,
  Eye,
  EyeOff,
  Leaf,
  LockKeyhole,
  Mail,
  ShieldCheck,
  UserRound,
  Clock,
  RefreshCw,
  CheckCircle2,
} from "lucide-react";

import api from "../services/api";

import { useAuth } from "../context/AuthContext";

import OtpInput from "../components/auth/OtpInput";

import useOtpCountdown, {
  formatCountdown,
} from "../hooks/useOtpCountdown";

import "./AuthPages.css";
import "./OtpPages.css";


export default function Register() {
  const { user } = useAuth();

  const navigate = useNavigate();

  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    confirm: "",
  });

  const [step, setStep] = useState(1);

  const [challengeId, setChallengeId] = useState("");

  const [otp, setOtp] = useState("");

  const [showPassword, setShowPassword] = useState(false);

  const [showConfirm, setShowConfirm] = useState(false);

  const [error, setError] = useState("");

  const [success, setSuccess] = useState("");

  const [busy, setBusy] = useState(false);

  const countdown = useOtpCountdown();


  // ======================================
  // FORM INPUT
  // ======================================

  function field(key) {
    return (event) => {
      setForm((previous) => ({
        ...previous,
        [key]: event.target.value,
      }));
    };
  }


  function getPayload() {
    return {
      username: form.username.trim(),

      email: form.email.trim().toLowerCase(),

      password: form.password,
    };
  }


  // ======================================
  // VALIDATE REGISTRATION
  // ======================================

  function validateForm() {
    if (
      !/^[A-Za-z0-9_]{3,50}$/.test(
        form.username.trim()
      )
    ) {
      return (
        "Tên đăng nhập phải có 3-50 ký tự, " +
        "gồm chữ, số và dấu gạch dưới."
      );
    }

    const email = form.email.trim().toLowerCase();

    const gmailPattern =
      /^[a-z0-9]+(?:\.[a-z0-9]+)*(?:\+[a-z0-9._-]+)?@gmail\.com$/;

    if (!gmailPattern.test(email)) {
      return "Vui lòng sử dụng địa chỉ Gmail hợp lệ.";
    }

    if (
      form.password.length < 12 ||
      form.password.length > 128
    ) {
      return "Mật khẩu phải có 12-128 ký tự.";
    }

    if (form.password !== form.confirm) {
      return "Mật khẩu xác nhận không khớp.";
    }

    return "";
  }


  // ======================================
  // REQUEST OTP
  // ======================================

  async function sendOtp() {
    if (busy) return;

    const validationError = validateForm();

    if (validationError) {
      setError(validationError);
      return;
    }

    setError("");
    setSuccess("");
    setBusy(true);

    try {
      const response = await api.post(
        "/api/auth/register/request-otp",

        getPayload(),

        { timeout: 120000 }
      );

      const data = response.data;

      if (!data.challenge_id) {
        throw new Error(
          "Không nhận được mã yêu cầu xác minh."
        );
      }

      setChallengeId(data.challenge_id);

      setOtp("");

      countdown.start(data);

      setStep(2);

      setSuccess(
        "Mã OTP đã được gửi. Vui lòng kiểm tra Gmail."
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


  // ======================================
  // VERIFY OTP AND REGISTER
  // ======================================

  async function verifyAndRegister() {
    if (busy) return;

    setError("");
    setSuccess("");

    if (!challengeId) {
      setError("Vui lòng yêu cầu mã OTP.");
      return;
    }

    if (!/^[0-9]{6}$/.test(otp)) {
      setError("Vui lòng nhập mã OTP gồm 6 chữ số.");
      return;
    }

    if (countdown.expired) {
      setError("Mã OTP đã hết hạn. Hãy gửi lại mã.");
      return;
    }

    setBusy(true);

    try {
      await api.post(
        "/api/auth/register",

        {
          ...getPayload(),

          challenge_id: challengeId,

          otp: otp,
        },

        { timeout: 120000 }
      );

      setForm({
        username: "",
        email: "",
        password: "",
        confirm: "",
      });

      setOtp("");

      setChallengeId("");

      countdown.reset();

      navigate("/login", {
        replace: true,

        state: {
          registered: true,
        },
      });

    } catch (err) {
      setError(
        err.response?.data?.message ||
        err.message ||
        "Xác minh OTP thất bại."
      );

    } finally {
      setBusy(false);
    }
  }


  // ======================================
  // FORM SUBMIT
  // ======================================

  async function submit(event) {
    event.preventDefault();

    if (step === 1) {
      await sendOtp();
    } else {
      await verifyAndRegister();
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


  if (user) {
    return (
      <Navigate
        to={user.role === "ADMIN" ? "/admin" : "/home"}
        replace
      />
    );
  }


  // ======================================
  // USER INTERFACE
  // ======================================

  return (
    <main className="webgis-auth">

      <section className="webgis-auth-visual">

        <div className="webgis-auth-visual-content">

          <div className="webgis-auth-brand">

            <div className="webgis-auth-brand-icon">
              <Leaf size={27} />
            </div>

            <div>
              <strong>WebGIS Quảng Trị</strong>

              <span>
                Viễn thám & Biến đổi khí hậu
              </span>
            </div>

          </div>

          <div className="webgis-auth-hero">

            <span className="webgis-auth-eyebrow">
              THAM GIA HỆ THỐNG WEBGIS
            </span>

            <h1>
              Kết nối dữ liệu.
              <br />
              Khám phá môi trường.
            </h1>

            <p>
              Tạo tài khoản để truy cập bản đồ viễn thám,
              phân tích dữ liệu khí hậu, theo dõi hạn hán
              và so sánh biến động giữa hai khoảng thời gian.
            </p>

            <div className="webgis-auth-tags">
              <span>Bản đồ WebGIS</span>
              <span>Phân tích khí hậu</span>
              <span>So sánh & đánh giá</span>
            </div>

          </div>

          <div className="webgis-auth-visual-footer">
            <span>WebGIS Quảng Trị</span>
            <span>MODIS · ERA5-Land</span>
          </div>

        </div>

      </section>


      <section className="webgis-auth-panel">

        <div className="webgis-auth-panel-inner">

          <div className="webgis-auth-mobile-brand">
            <Leaf size={25} />
            <strong>WebGIS Quảng Trị</strong>
          </div>

          <div className="webgis-auth-form-heading">

            <div className="webgis-auth-welcome">

              <ShieldCheck size={16} />

              {step === 1
                ? "TẠO TÀI KHOẢN MỚI"
                : "XÁC MINH GMAIL"}

            </div>

            <h2>
              {step === 1
                ? "Bắt đầu khám phá!"
                : "Xác minh Gmail"}
            </h2>

            <p>
              {step === 1
                ? "Đăng ký tài khoản người dùng WebGIS Quảng Trị."
                : "Xác minh quyền sở hữu Gmail để hoàn tất đăng ký."}
            </p>

          </div>


          <div className="webgis-otp-steps">

            <div className="webgis-otp-step active">

              <span className="webgis-otp-step-number">
                {step === 2
                  ? <CheckCircle2 size={18} />
                  : "1"}
              </span>

              <span>Thông tin tài khoản</span>

            </div>

            <div className="webgis-otp-step-line" />

            <div
              className={
                "webgis-otp-step " +
                (step === 2 ? "active" : "")
              }
            >

              <span className="webgis-otp-step-number">
                2
              </span>

              <span>Xác minh Gmail</span>

            </div>

          </div>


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

                  <label htmlFor="reg-username">
                    Tên đăng nhập
                  </label>

                  <div className="webgis-auth-input-wrap">

                    <UserRound size={19} />

                    <input
                      id="reg-username"
                      placeholder="Nhập tên đăng nhập"
                      autoComplete="username"
                      minLength={3}
                      maxLength={50}
                      value={form.username}
                      onChange={field("username")}
                      disabled={busy}
                      required
                    />

                  </div>

                </div>


                <div className="webgis-auth-field">

                  <label htmlFor="reg-email">
                    Địa chỉ Gmail
                  </label>

                  <div className="webgis-auth-input-wrap">

                    <Mail size={19} />

                    <input
                      id="reg-email"
                      type="email"
                      placeholder="example@gmail.com"
                      autoComplete="email"
                      maxLength={254}
                      value={form.email}
                      onChange={field("email")}
                      disabled={busy}
                      required
                    />

                  </div>

                  <p className="webgis-otp-hint">
                    Gmail phải có thật và có thể nhận mã OTP.
                  </p>

                </div>


                <div className="webgis-auth-field">

                  <label htmlFor="reg-password">
                    Mật khẩu
                  </label>

                  <div className="webgis-auth-input-wrap">

                    <LockKeyhole size={19} />

                    <input
                      id="reg-password"
                      type={showPassword ? "text" : "password"}
                      placeholder="Tối thiểu 12 ký tự"
                      autoComplete="new-password"
                      minLength={12}
                      maxLength={128}
                      value={form.password}
                      onChange={field("password")}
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


                <div className="webgis-auth-field">

                  <label htmlFor="reg-confirm">
                    Xác nhận mật khẩu
                  </label>

                  <div className="webgis-auth-input-wrap">

                    <LockKeyhole size={19} />

                    <input
                      id="reg-confirm"
                      type={showConfirm ? "text" : "password"}
                      placeholder="Nhập lại mật khẩu"
                      autoComplete="new-password"
                      minLength={12}
                      maxLength={128}
                      value={form.confirm}
                      onChange={field("confirm")}
                      disabled={busy}
                      required
                    />

                    <button
                      type="button"
                      className="webgis-auth-eye"
                      onClick={() =>
                        setShowConfirm(!showConfirm)
                      }
                      aria-label={
                        showConfirm
                          ? "Ẩn mật khẩu"
                          : "Hiện mật khẩu"
                      }
                    >
                      {showConfirm
                        ? <EyeOff size={19} />
                        : <Eye size={19} />}
                    </button>

                  </div>

                </div>


                <button
                  className="webgis-auth-submit"
                  type="submit"
                  disabled={busy}
                >

                  {busy
                    ? "Đang gửi mã OTP..."
                    : "Gửi mã xác thực OTP"}

                  {!busy && <ArrowRight size={19} />}

                </button>

              </>

            ) : (

              <>

                <div className="webgis-otp-email">

                  <Mail size={24} />

                  <div>

                    <span>Mã xác thực được gửi đến</span>

                    <strong>{form.email}</strong>

                  </div>

                </div>


                <OtpInput
                  value={otp}
                  onChange={setOtp}
                  disabled={busy}
                  id="register-otp"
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
                    : "Xác minh và đăng ký"}

                  {!busy && <ShieldCheck size={19} />}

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

                  Quay lại thông tin đăng ký

                </button>

              </>

            )}


            <div className="webgis-auth-switch">

              Đã có tài khoản?{" "}

              <Link to="/login">
                Đăng nhập ngay
              </Link>

            </div>

          </form>


          <div className="webgis-auth-bottom">

            <ShieldCheck size={16} />

            Tài khoản mới sử dụng quyền USER

          </div>

        </div>

      </section>

    </main>
  );
}
