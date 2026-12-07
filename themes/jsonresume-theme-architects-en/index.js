import { render as renderBase } from 'jsonresume-theme-architects-portfolio';

export async function render(resume) {
  let html = await renderBase(resume);

  // basics.wechat → append to the contact line (custom field the base theme doesn't know)
  const wechat = resume?.basics?.wechat;
  if (wechat) {
    html = html.replace(
      /(<div[^>]*class="[^"]*resume-contact[^"]*"[^>]*>)([\s\S]*?)(<\/div>)/,
      (_, open, inner, close) =>
        open +
        inner +
        '<span aria-hidden="true" style="color:#9ca3af">•</span>' +
        `<span style="display:inline-flex;align-items:center;gap:4px" aria-label="WeChat">WeChat: ${wechat}</span>` +
        close,
    );
  }

  // the summary <p> sits right before </header>; turn preserved newlines (YAML `|`) into <br/>
  html = html.replace(
    /(<p[^>]*>)([^<]*)(<\/p><\/header>)/,
    (_, open, text, close) => open + text.trimEnd().replace(/\n/g, '<br/>') + close,
  );

  // move the Education section above Experience (sections are flat, not nested;
  // use function replacement to avoid $-escaping issues)
  const sectionRe = /<section class="[^"]*resume-section[^"]*">[\s\S]*?<\/section>/g;
  const sections = html.match(sectionRe) || [];
  const eduSec = sections.find((s) => /<h2[^>]*>Education<\/h2>/.test(s));
  const workSec = sections.find((s) => /<h2[^>]*>Experience<\/h2>/.test(s));
  if (eduSec && workSec && sections.indexOf(eduSec) > sections.indexOf(workSec)) {
    html = html.replace(eduSec, () => '').replace(workSec, () => eduSec + workSec);
  }

  // remove the redundant divider line and extra bottom spacing under <header>, unify non-link contact item color
  html = html.replace(
    '</head>',
    '<style>header{border-bottom:none!important;padding-bottom:0!important;margin-bottom:0!important;}.resume-contact>span:not([aria-hidden]){color:#4b5563;}</style></head>',
  );

  return html;
}
