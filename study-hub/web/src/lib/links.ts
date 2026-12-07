export function routeForInternalHref(href: string, currentOrigin = window.location.origin): string | null {
  if (!href || href.startsWith('javascript:') || href.startsWith('mailto:') || href.startsWith('tel:')) return null;
  let url: URL;
  try {
    url = new URL(href, currentOrigin);
  } catch {
    return null;
  }
  if (url.origin !== currentOrigin) return null;
  const path = url.pathname;
  const suffix = `${url.search}${url.hash}`;
  if (path === '/route' || path === '/route.html') return `/route${suffix}`;
  if (path === '/library' || path === '/library.html') return `/library${suffix}`;
  if (path === '/quiz' || path === '/quiz/' || path === '/quiz/index.html') return `/quiz${suffix}`;
  if (path.startsWith('/quiz/')) return `${path}${suffix}`;
  if (path === '/docs' || path === '/docs/' || path.startsWith('/docs/')) return `${path}${suffix}`;
  if (path === '/') return `/${suffix}`;
  return null;
}

export function isProbablyExternal(href: string) {
  return /^(https?:|mailto:|tel:)/i.test(href);
}

export function quizPath(id: string) {
  return `/quiz/${encodeURIComponent(id)}.html`;
}

export function docPathFromRel(rel: string) {
  return `/docs/${rel.replace(/\.md$/, '.html')}`;
}

export function stripQuizHtml(idParam: string | undefined) {
  return decodeURIComponent(idParam || '').replace(/\.html$/, '');
}

export function encodeDocQuery(rel: string) {
  return encodeURIComponent(rel);
}
