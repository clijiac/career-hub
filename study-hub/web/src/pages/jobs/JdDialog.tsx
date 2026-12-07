import { useEffect, useState } from 'react';
import { toast } from 'sonner';
import { jobsApi, type JobItem } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { asString, extractJdFields, formatError } from './utils';
import type { JobsConfig } from './types';

interface JdFormState {
  description: string;
  title: string;
  company: string;
  location: string;
  salary: string;
  contact: string;
  url: string;
  track: string;
  publish_time: string;
}

type ExtractedField = 'title' | 'location' | 'salary' | 'contact';

const emptyForm: JdFormState = {
  description: '',
  title: '',
  company: '',
  location: '',
  salary: '',
  contact: '',
  url: '',
  track: '',
  publish_time: '',
};

const fieldClass = 'h-8 rounded-md border border-line-strong bg-surface px-2 text-xs text-foreground shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/35';

interface JdDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  editingJob: JobItem | null;
  config: JobsConfig;
  onSaved: () => void;
}

export function JdDialog({ open, onOpenChange, editingJob, config, onSaved }: JdDialogProps) {
  const [form, setForm] = useState<JdFormState>(emptyForm);
  const [touched, setTouched] = useState<Record<ExtractedField, boolean>>({ title: false, location: false, salary: false, contact: false });
  const [hint, setHint] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setHint('');
    setSaving(false);
    if (editingJob) {
      setTouched({
        title: Boolean(editingJob.title),
        location: Boolean(editingJob.location),
        salary: Boolean(editingJob.salary),
        contact: Boolean(editingJob.contact),
      });
      setForm({
        description: asString(editingJob.description),
        title: asString(editingJob.title),
        company: asString(editingJob.company),
        location: asString(editingJob.location),
        salary: asString(editingJob.salary),
        contact: asString(editingJob.contact),
        url: asString(editingJob.url),
        track: asString(editingJob.track).split(',')[0] || '',
        publish_time: asString(editingJob.publish_time).slice(0, 10),
      });
    } else {
      setTouched({ title: false, location: false, salary: false, contact: false });
      setForm(emptyForm);
    }
  }, [open, editingJob]);

  const updateField = (field: keyof JdFormState, value: string, extractedField?: ExtractedField) => {
    if (extractedField) setTouched((prev) => ({ ...prev, [extractedField]: true }));
    setForm((prev) => ({ ...prev, [field]: value }));
    if (hint) setHint('');
  };

  const handleRawChange = (value: string) => {
    if (editingJob) {
      setForm((prev) => ({ ...prev, description: value }));
      return;
    }
    const auto = extractJdFields(value, config.jd_rules);
    const additions: Partial<JdFormState> = {};
    const hits: string[] = [];
    if (!touched.salary && auto.salary) {
      additions.salary = auto.salary;
      hits.push('薪资');
    }
    if (!touched.contact && auto.contact) {
      additions.contact = auto.contact;
      hits.push('联系方式');
    }
    if (!touched.location && auto.location) {
      additions.location = auto.location;
      hits.push('地点');
    }
    if (!touched.title && auto.title) {
      additions.title = auto.title;
      hits.push('职位名');
    }
    setForm((prev) => ({ ...prev, ...additions, description: value }));
    setHint(hits.length ? `已自动抽取：${hits.join('、')}（可改）` : '');
  };

  const save = async () => {
    const body = {
      description: form.description.trim(),
      title: form.title.trim(),
      company: form.company.trim(),
      location: form.location.trim(),
      salary: form.salary.trim(),
      contact: form.contact.trim(),
      url: form.url.trim(),
      track: form.track,
      publish_time: form.publish_time,
    };
    if (!body.description) {
      setHint('JD 正文必填');
      return;
    }
    setSaving(true);
    setHint('');
    try {
      const payload = editingJob
        ? await jobsApi.updateJd({ ...body, k: editingJob.k })
        : await jobsApi.createJd(body);
      if (payload.ok !== true) throw new Error(asString(payload.error, '保存失败'));
      toast.success(editingJob ? '录入 JD 已更新' : 'JD 已录入');
      onOpenChange(false);
      onSaved();
    } catch (err) {
      setHint(formatError(err));
      toast.error(`保存失败: ${formatError(err)}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent id="jdModal" className="max-h-[90vh] max-w-3xl 3xl:max-w-4xl overflow-y-auto p-0 [&>button]:hidden">
        <DialogHeader className="flex-row items-center justify-between border-b border-line px-5 py-4">
          <div>
            <DialogTitle id="jdmTitle">{editingJob ? '编辑录入 JD' : '录入 JD'}</DialogTitle>
            <DialogDescription className="mt-1 text-xs">粘贴原文后自动抽取薪资、地点、联系方式；手动改过的字段不会被覆盖。</DialogDescription>
          </div>
          <DialogClose id="jdmClose" className="rounded-md px-2 py-1 text-muted transition-colors hover:bg-elevated hover:text-foreground" title="关闭">✕</DialogClose>
        </DialogHeader>
        <div className="px-5 py-4">
          <Textarea
            id="jdRaw"
            rows={10}
            autoFocus={!editingJob}
            value={form.description}
            placeholder="粘贴 JD 全文（微信/电鸭/BOSS 复制文本均可）。空缺的薪资/地点/联系方式会自动从正文抽取，保存后可再编辑。"
            onChange={(event) => handleRawChange(event.target.value)}
            className="min-h-52 3xl:min-h-72 font-mono text-xs leading-relaxed"
          />
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <label className="flex flex-col gap-1.5 text-xs text-secondary">职位名
              <Input id="jdTitle" value={form.title} placeholder="留空取正文首行" className="h-8 text-xs" onChange={(event) => updateField('title', event.target.value, 'title')} />
            </label>
            <label className="flex flex-col gap-1.5 text-xs text-secondary">公司
              <Input id="jdCompany" value={form.company} className="h-8 text-xs" onChange={(event) => updateField('company', event.target.value)} />
            </label>
            <label className="flex flex-col gap-1.5 text-xs text-secondary">地点
              <Input id="jdLocation" value={form.location} placeholder="自动抽取" className="h-8 text-xs" onChange={(event) => updateField('location', event.target.value, 'location')} />
            </label>
            <label className="flex flex-col gap-1.5 text-xs text-secondary">薪资
              <Input id="jdSalary" value={form.salary} placeholder="自动抽取" className="h-8 text-xs" onChange={(event) => updateField('salary', event.target.value, 'salary')} />
            </label>
            <label className="flex flex-col gap-1.5 text-xs text-secondary">联系方式
              <Input id="jdContact" value={form.contact} placeholder="邮箱/微信，自动抽取" className="h-8 text-xs" onChange={(event) => updateField('contact', event.target.value, 'contact')} />
            </label>
            <label className="flex flex-col gap-1.5 text-xs text-secondary">链接
              <Input id="jdUrl" value={form.url} placeholder="原始帖子链接（可空）" className="h-8 text-xs" onChange={(event) => updateField('url', event.target.value)} />
            </label>
            <label className="flex flex-col gap-1.5 text-xs text-secondary">赛道
              <select id="jdTrack" value={form.track} className={fieldClass} onChange={(event) => updateField('track', event.target.value)}>
                <option value="">未指定</option>
                {Object.keys(config.tracks).map((track) => <option key={track} value={track}>{track}</option>)}
              </select>
            </label>
            <label className="flex flex-col gap-1.5 text-xs text-secondary">发布日期
              <Input id="jdPub" type="date" value={form.publish_time} className="h-8 text-xs" onChange={(event) => updateField('publish_time', event.target.value)} />
            </label>
          </div>
        </div>
        <div className="flex items-center justify-between gap-3 border-t border-line px-5 py-4">
          <span id="jdmHint" className="min-w-0 flex-1 truncate text-xs text-muted">{hint}</span>
          <Button id="jdmSave" onClick={() => void save()} disabled={saving}>{saving ? '保存中…' : '保存'}</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
