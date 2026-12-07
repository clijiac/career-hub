import { render as renderBase } from 'jsonresume-theme-architects-portfolio';

// 模板内置的节标题（Resume.jsx 中硬编码）→ 中文
const SECTION_TITLES = {
  Experience: '工作经历',
  Skills: '专业技能',
  Education: '教育背景',
  Projects: '项目经验',
  Volunteer: '志愿经历',
  Awards: '获奖情况',
  Certificates: '证书',
  Publications: '发表作品',
  Languages: '语言能力',
  Interests: '兴趣爱好',
  References: '推荐人',
};

const MONTHS = {
  Jan: 1, Feb: 2, Mar: 3, Apr: 4, May: 5, Jun: 6,
  Jul: 7, Aug: 8, Sep: 9, Oct: 10, Nov: 11, Dec: 12,
};

// "Feb 2024" → "2024年2月"；"Present" → "至今"
const zhDate = (text) =>
  text
    .replace(
      /\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})\b/g,
      (_, m, y) => `${y}年${MONTHS[m]}月`,
    )
    .replace(/\bPresent\b/g, '至今');

export async function render(resume) {
  const gender = resume?.basics?.gender;
  const loc = resume?.basics?.location;
  const locationStr =
    typeof loc === 'string'
      ? loc
      : [loc?.city, loc?.region, loc?.countryCode].filter(Boolean).join(', ');
  const baseResume = locationStr
    ? { ...resume, basics: { ...resume.basics, location: undefined } }
    : resume;

  let html = await renderBase(baseResume);

  const prefixItems = [];
  if (gender) {
    prefixItems.push(
      `<span style="display:inline-flex;align-items:center;gap:4px" aria-label="Gender">${gender}</span>`,
    );
  }
  if (locationStr) {
    prefixItems.push(
      `<span style="display:inline-flex;align-items:center;gap:4px" aria-label="Location">${locationStr}</span>`,
    );
  }
  if (prefixItems.length > 0) {
    const sep = '<span aria-hidden="true" style="color:#9ca3af">•</span>';
    const prefixHtml = prefixItems.join(sep);
    html = html.replace(
      /(<div[^>]*class="[^"]*resume-contact[^"]*"[^>]*>)([\s\S]*?)(<\/div>)/,
      (_, open, inner, close) =>
        open + prefixHtml + (inner ? sep + inner : '') + close,
    );
  }

  // basics.wechat → 追加到联系方式行末尾（主题不认识的自定义字段）
  const wechat = resume?.basics?.wechat;
  if (wechat) {
    html = html.replace(
      /(<div[^>]*class="[^"]*resume-contact[^"]*"[^>]*>)([\s\S]*?)(<\/div>)/,
      (_, open, inner, close) =>
        open +
        inner +
        '<span aria-hidden="true" style="color:#9ca3af">•</span>' +
        `<span style="display:inline-flex;align-items:center;gap:4px" aria-label="WeChat">微信: ${wechat}</span>` +
        close,
    );
  }

  html = html
    .replace(
      /(<h2[^>]*>)([A-Za-z]+)(<\/h2>)/g,
      (_, open, title, close) => open + (SECTION_TITLES[title] ?? title) + close,
    )
    .replace(
      /(<span[^>]*resume-date-range[^>]*>)([^<]+)/g,
      (_, open, dateText) => open + zhDate(dateText),
    )
    .replace('lang="en"', 'lang="zh-CN"')
    .replace(/(<title>[^<]*?) - Resume(<\/title>)/, '$1 - 简历$2')
    // summary 的 <p> 紧贴 </header>，把其中保留的换行转成 <br/>（YAML `|` 里几个换行就显示几行）
    .replace(
      /(<p[^>]*>)([^<]*)(<\/p><\/header>)/,
      (_, open, text, close) => open + text.trimEnd().replace(/\n/g, '<br/>') + close,
    );

  // 教育背景 section 上移到工作经历之前（section 平铺不嵌套；用函数替换避免 $ 特殊符问题）
  const sectionRe = /<section class="[^"]*resume-section[^"]*">[\s\S]*?<\/section>/g;
  const sections = html.match(sectionRe) || [];
  const eduSec = sections.find((s) => /<h2[^>]*>教育背景<\/h2>/.test(s));
  const workSec = sections.find((s) => /<h2[^>]*>工作经历<\/h2>/.test(s));
  if (eduSec && workSec && sections.indexOf(eduSec) > sections.indexOf(workSec)) {
    html = html.replace(eduSec, () => '').replace(workSec, () => eduSec + workSec);
  }

  // 去掉 header 底部（个人描述与首个节之间）的多余分隔线与多余留白，并统一联系方式非链接项颜色
  html = html.replace(
    '</head>',
    '<style>header{border-bottom:none!important;padding-bottom:0!important;margin-bottom:0!important;}.resume-contact>span:not([aria-hidden]){color:#4b5563;}</style></head>',
  );

  return html;
}
