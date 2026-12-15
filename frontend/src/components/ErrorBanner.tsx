interface ErrorBannerProps {
  code: string;
  message: string;
}

export default function ErrorBanner({ code, message }: ErrorBannerProps) {
  return (
    <div className="error-banner" role="alert">
      <span className="error-code">{code}</span>
      <p className="error-message">{message}</p>
    </div>
  );
}
