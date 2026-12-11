import { useEffect, useRef, type ReactNode } from 'react';

type Props = {
  title: string;
  subtitle?: string;
  children: ReactNode;
  footer?: ReactNode;
};

// Every screen has one h1 that receives focus on arrival, so screen readers start at the top.
export function Screen({ title, subtitle, children, footer }: Props) {
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    headingRef.current?.focus();
    document.title = `${title} · VisitX`;
  }, [title]);

  return (
    <main className="screen">
      <header className="screen-header">
        <h1 ref={headingRef} tabIndex={-1}>
          {title}
        </h1>
        {subtitle && <p className="subtitle">{subtitle}</p>}
      </header>
      <div className="screen-body">{children}</div>
      {footer && <footer className="screen-footer">{footer}</footer>}
    </main>
  );
}
