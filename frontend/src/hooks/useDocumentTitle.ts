import { useEffect } from 'react';

/**
 * Sets the browser tab title for the current page, prefixed with the
 * product name. Example: useDocumentTitle('Dashboard') -> "Dashboard · Tharunam".
 */
export function useDocumentTitle(title: string): void {
  useEffect(() => {
    const previousTitle = document.title;
    document.title = `${title} · Tharunam`;
    return () => {
      document.title = previousTitle;
    };
  }, [title]);
}
