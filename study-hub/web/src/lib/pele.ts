type PeleInstance = {
  update: (source?: string) => void;
  destroy?: () => void;
};

type PeleGlobal = {
  mount: (element: HTMLElement, source: string) => PeleInstance;
};

declare global {
  interface Window {
    pele?: PeleGlobal;
  }
}

type PeleHost = HTMLElement & { _pele?: PeleInstance };

const PELE_URL = '/assets/vendor/pele.global.js';
let peleLoadPromise: Promise<void> | null = null;

function loadScript(src: string) {
  return new Promise<void>((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>(`script[src="${src}"]`);
    if (existing) {
      if (window.pele) resolve();
      else {
        existing.addEventListener('load', () => resolve(), { once: true });
        existing.addEventListener('error', () => reject(new Error(`failed to load ${src}`)), { once: true });
      }
      return;
    }
    const script = document.createElement('script');
    script.src = src;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`failed to load ${src}`));
    document.head.appendChild(script);
  });
}

export function loadPele() {
  if (!peleLoadPromise) peleLoadPromise = loadScript(PELE_URL);
  return peleLoadPromise;
}

function collectMermaidBlocks(root: ParentNode): PeleHost[] {
  const hosts = new Set<PeleHost>();
  root.querySelectorAll<PeleHost>('pre.mermaid, .mermaid').forEach((el) => {
    if (el instanceof HTMLElement) hosts.add(el);
  });
  root.querySelectorAll<HTMLElement>('pre code.language-mermaid, pre code.lang-mermaid').forEach((code) => {
    const pre = code.closest('pre') as PeleHost | null;
    if (pre) {
      pre.classList.add('mermaid');
      hosts.add(pre);
    }
  });
  return [...hosts];
}

/* ---------- click-to-zoom lightbox ---------- */

let overlay: HTMLDivElement | null = null;
let returnFocus: HTMLElement | null = null;
let slot: Comment | null = null;
let svgState: { style: string | null; width: string | null; height: string | null } | null = null;

function closePeleLightbox() {
  if (!overlay) return;
  const svg = overlay.querySelector('svg');
  if (svg && slot?.parentNode) {
    if (svgState?.style != null) svg.setAttribute('style', svgState.style);
    else svg.removeAttribute('style');
    if (svgState?.width != null) svg.setAttribute('width', svgState.width);
    else svg.removeAttribute('width');
    if (svgState?.height != null) svg.setAttribute('height', svgState.height);
    else svg.removeAttribute('height');
    slot.parentNode.insertBefore(svg, slot);
    slot.remove();
  }
  overlay.remove();
  overlay = null;
  slot = null;
  svgState = null;
  document.body.style.overflow = '';
  returnFocus?.focus?.();
  returnFocus = null;
}

function openPeleLightbox(pre: HTMLElement) {
  const svg = pre.querySelector('svg');
  if (!svg || overlay) return;
  returnFocus = pre.querySelector<HTMLElement>('.mm-zoom');
  slot = document.createComment('pele-slot');
  pre.insertBefore(slot, svg);
  svgState = {
    style: svg.getAttribute('style'),
    width: svg.getAttribute('width'),
    height: svg.getAttribute('height'),
  };
  overlay = document.createElement('div');
  overlay.className = 'mm-ov';
  overlay.setAttribute('role', 'dialog');
  overlay.setAttribute('aria-modal', 'true');
  overlay.setAttribute('aria-label', '放大图表');
  const close = document.createElement('button');
  close.className = 'mm-close';
  close.textContent = '✕ 关闭（Esc）';
  overlay.appendChild(close);
  // Move rather than clone: Mermaid SVG ids/markers must stay attached to the original nodes.
  overlay.appendChild(svg);
  svg.setAttribute('width', '100%');
  svg.setAttribute('height', '100%');
  svg.style.cssText = 'width:100%;height:100%;max-width:none;cursor:default';
  document.body.appendChild(overlay);
  document.body.style.overflow = 'hidden';
  close.addEventListener('click', closePeleLightbox);
  overlay.addEventListener('click', (event) => {
    if (event.target === overlay) closePeleLightbox();
  });
  close.focus();
}

if (typeof document !== 'undefined') {
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && overlay) {
      event.preventDefault();
      closePeleLightbox();
    }
  });
}

function addZoomButtons(hosts: HTMLElement[]) {
  for (const pre of hosts) {
    const svg = pre.querySelector('svg');
    if (!svg) continue;
    svg.style.cursor = 'zoom-in';
    if (!svg.dataset.mmClick) {
      svg.dataset.mmClick = '1';
      svg.addEventListener('click', () => openPeleLightbox(pre));
    }
    if (!pre.querySelector('.mm-zoom')) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'mm-zoom';
      button.textContent = '⤢ 放大';
      button.title = '放大查看（Esc 关闭）';
      button.addEventListener('click', (event) => {
        event.stopPropagation();
        openPeleLightbox(pre);
      });
      pre.appendChild(button);
    }
  }
}

export async function renderPeleBlocks(root: ParentNode) {
  const hosts = collectMermaidBlocks(root);
  if (!hosts.length) return;
  closePeleLightbox();
  for (const host of hosts) {
    if (!host.dataset.msrc) host.dataset.msrc = host.textContent || '';
  }
  await loadPele();
  if (!window.pele) throw new Error('Pele global is unavailable');
  for (const host of hosts) {
    try {
      const source = host.dataset.msrc || '';
      if (host._pele) host._pele.update(source);
      else host._pele = window.pele.mount(host, source);
    } catch (error) {
      host.textContent = `图渲染失败: ${error instanceof Error ? error.message : String(error)}`;
      console.warn('pele render failed', error);
    }
  }
  addZoomButtons(hosts);
}

export function refreshPeleBlocks(root: ParentNode) {
  const hosts = collectMermaidBlocks(root);
  for (const host of hosts) {
    if (host._pele && host.dataset.msrc) host._pele.update(host.dataset.msrc);
  }
  addZoomButtons(hosts);
}

export { closePeleLightbox };
