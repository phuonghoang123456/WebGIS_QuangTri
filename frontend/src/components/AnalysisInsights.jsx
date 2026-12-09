
import React from "react";

const LEVEL_STYLES = {
  success: {
    background: "#f0fdf4",
    border: "#bbf7d0",
    accent: "#15803d",
    label: "Đánh giá",
    symbol: "✓",
  },

  info: {
    background: "#eff6ff",
    border: "#bfdbfe",
    accent: "#1d4ed8",
    label: "Phân tích",
    symbol: "i",
  },

  warning: {
    background: "#fffbeb",
    border: "#fde68a",
    accent: "#b45309",
    label: "Cần theo dõi",
    symbol: "!",
  },

  danger: {
    background: "#fef2f2",
    border: "#fecaca",
    accent: "#b91c1c",
    label: "Cảnh báo tham khảo",
    symbol: "!",
  },

  neutral: {
    background: "#f8fafc",
    border: "#e2e8f0",
    accent: "#64748b",
    label: "Lưu ý",
    symbol: "i",
  },
};

export default function AnalysisInsights({
  title = "Nhận xét và đánh giá",
  subtitle = "Nhận xét tự động dựa trên kết quả phân tích.",
  insights = [],
  loading = false,
}) {
  const items = Array.isArray(insights)
    ? insights.filter(
        (item) => item && item.text
      )
    : [];

  const cardStyle = {
    background: "#ffffff",
    border: "1px solid #dce5e2",
    borderRadius: "18px",
    padding: "24px",
    marginTop: "24px",
    boxShadow: "0 2px 5px rgba(0,0,0,0.04)",
  };

  return (
    <section
      style={cardStyle}
      aria-label={title}
    >
      {/* HEADER */}
      <div
        style={{
          display: "flex",
          alignItems: "flex-start",
          gap: "14px",
          marginBottom: "20px",
        }}
      >
        <div
          style={{
            width: "46px",
            height: "46px",
            borderRadius: "12px",
            background: "#d1fae5",
            color: "#047857",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            flexShrink: 0,
          }}
        >
          <svg
            width="25"
            height="25"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M3 3v18h18" />
            <path d="m7 14 4-4 4 3 5-7" />
            <path d="M16 6h4v4" />
          </svg>
        </div>

        <div>
          <div
            style={{
              color: "#087f70",
              fontSize: "12px",
              fontWeight: 700,
              letterSpacing: "0.8px",
              textTransform: "uppercase",
              marginBottom: "5px",
            }}
          >
            Phân tích tự động
          </div>

          <h2
            style={{
              fontSize: "20px",
              fontWeight: 700,
              color: "#102a43",
              margin: 0,
            }}
          >
            {title}
          </h2>

          <p
            style={{
              color: "#64748b",
              fontSize: "14px",
              lineHeight: 1.6,
              margin: "8px 0 0",
            }}
          >
            {subtitle}
          </p>
        </div>
      </div>

      {/* LOADING */}
      {loading ? (
        <div
          role="status"
          style={{
            padding: "20px",
            background: "#f8fafc",
            borderRadius: "10px",
            color: "#64748b",
          }}
        >
          Đang tổng hợp và phân tích dữ liệu...
        </div>
      ) : items.length === 0 ? (
        <div
          style={{
            padding: "20px",
            border: "1px dashed #cbd5e1",
            borderRadius: "10px",
            color: "#64748b",
            textAlign: "center",
          }}
        >
          Hãy thực hiện phân tích để hệ thống
          đưa ra nhận xét.
        </div>
      ) : (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "minmax(0, 1fr)",
            gap: "12px",
          }}
        >
          {items.map((item, index) => {
            const style =
              LEVEL_STYLES[item.level] ||
              LEVEL_STYLES.neutral;

            return (
              <article
                key={`${item.title}-${index}`}
                style={{
                  background: style.background,
                  border: `1px solid ${style.border}`,
                  borderLeft:
                    `4px solid ${style.accent}`,
                  borderRadius: "10px",
                  padding: "16px",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    flexWrap: "wrap",
                    gap: "9px",
                    marginBottom: "8px",
                  }}
                >
                  <span
                    aria-hidden="true"
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      justifyContent: "center",
                      width: "23px",
                      height: "23px",
                      borderRadius: "50%",
                      background: style.accent,
                      color: "#ffffff",
                      fontSize: "14px",
                      fontWeight: 700,
                    }}
                  >
                    {style.symbol}
                  </span>

                  <strong
                    style={{
                      fontSize: "15px",
                      color: "#102a43",
                    }}
                  >
                    {item.title}
                  </strong>

                  <span
                    style={{
                      color: style.accent,
                      fontSize: "12px",
                      fontWeight: 600,
                    }}
                  >
                    {style.label}
                  </span>
                </div>

                <p
                  style={{
                    margin: 0,
                    color: "#334155",
                    fontSize: "14px",
                    lineHeight: 1.8,
                    overflowWrap: "anywhere",
                  }}
                >
                  {item.text}
                </p>
              </article>
            );
          })}
        </div>
      )}

      {/* FOOTER */}
      <div
        style={{
          borderTop: "1px solid #e2e8f0",
          marginTop: "20px",
          paddingTop: "14px",
          fontSize: "12px",
          lineHeight: 1.7,
          color: "#64748b",
        }}
      >
        Nhận xét được tạo tự động từ dữ liệu
        phân tích của hệ thống WebGIS Quảng Trị.
        Các đánh giá và cảnh báo chỉ mang tính
        tham khảo, không thay thế bản tin khí tượng
        hoặc kết quả kiểm chứng thực địa.
      </div>
    </section>
  );
}
