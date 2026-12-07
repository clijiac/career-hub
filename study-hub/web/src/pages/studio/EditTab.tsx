import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import CodeMirror, { type ReactCodeMirrorRef } from '@uiw/react-codemirror';
import { markdown } from '@codemirror/lang-markdown';
import { oneDark } from '@codemirror/theme-one-dark';
import { EditorView, keymap } from '@codemirror/view';
import { Prec } from '@codemirror/state';
import { Eye, EyeOff, FileText, ImagePlus, Loader2, Save, FileSearch } from 'lucide-react';
import { toast } from 'sonner';
import { studioApi } from '@/lib/api';
import { useThemeMode } from '@/lib/storage';
import { cn } from '@/lib/utils';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { MarkdownPreview } from './MarkdownPreview';
import type { StudioSaveFilePayload, StudioUploadImagePayload } from './studioTypes';
import { errorMessage, formatBytes, formatMtime } from './studioUtils';

interface EditTabProps {
  initialFile: string | null;
  fileCandidates: string[];
}

function uploadableClipboardFile(file: File) {
  if (/\.(png|jpe?g|webp|gif)$/i.test(file.name)) return file;
  const ext = {
    'image/png': '.png',
    'image/jpeg': '.jpg',
    'image/webp': '.webp',
    'image/gif': '.gif',
  }[file.type] || '.png';
  try {
    return new File([file], `pasted-image-${Date.now()}${ext}`, { type: file.type || 'image/png', lastModified: file.lastModified });
  } catch {
    return file;
  }
}

export function EditTab({ initialFile, fileCandidates }: EditTabProps) {
  const { mode } = useThemeMode();
  const editorRef = useRef<ReactCodeMirrorRef>(null);
  const requestedFileRef = useRef('');
  const [pathInput, setPathInput] = useState(initialFile || '');
  const [loadedPath, setLoadedPath] = useState('');
  const [content, setContent] = useState('');
  const [savedContent, setSavedContent] = useState('');
  const [mtime, setMtime] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [previewVisible, setPreviewVisible] = useState(true);

  const dirty = Boolean(loadedPath && content !== savedContent);
  const byteSize = useMemo(() => new Blob([content]).size, [content]);

  const loadFile = useCallback(async (path: string) => {
    const rel = path.trim();
    if (!rel) {
      toast.error('请输入或选择一个 Markdown 路径');
      return;
    }
    setLoading(true);
    try {
      const payload = await studioApi.file(rel);
      setPathInput(payload.path);
      setLoadedPath(payload.path);
      setContent(payload.content);
      setSavedContent(payload.content);
      setMtime(payload.mtime);
      toast.success(`已加载 ${payload.path}`);
    } catch (error) {
      toast.error(`文件加载失败: ${errorMessage(error)}`);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const file = initialFile?.trim();
    if (!file || requestedFileRef.current === file) return;
    requestedFileRef.current = file;
    setPathInput(file);
    void loadFile(file);
  }, [initialFile, loadFile]);

  const saveFile = useCallback(async () => {
    if (!loadedPath || saving) return;
    if (!dirty) {
      toast('文件没有未保存变更');
      return;
    }
    setSaving(true);
    try {
      const payload = await studioApi.saveFile(loadedPath, content).then((value) => value as unknown as StudioSaveFilePayload);
      setSavedContent(content);
      setMtime(payload.mtime);
      toast.success(`已保存 ${payload.path}（${formatBytes(payload.bytes)}）`);
    } catch (error) {
      toast.error(`保存失败: ${errorMessage(error)}`);
    } finally {
      setSaving(false);
    }
  }, [loadedPath, content, dirty, saving]);

  const saveRef = useRef(saveFile);
  saveRef.current = saveFile;

  const editorExtensions = useMemo(() => {
    const saveKeys = Prec.high(
      keymap.of([
        {
          key: 'Mod-s',
          run: () => {
            void saveRef.current();
            return true;
          },
        },
      ]),
    );
    return [markdown(), saveKeys, EditorView.lineWrapping];
  }, []);

  const insertAtCursor = useCallback((insert: string) => {
    const view = editorRef.current?.view;
    if (!view) {
      setContent((current) => current + insert);
      return;
    }
    const selection = view.state.selection.main;
    view.dispatch({
      changes: { from: selection.from, to: selection.to, insert },
      selection: { anchor: selection.from + insert.length },
      scrollIntoView: true,
      userEvent: 'input',
    });
    view.focus();
  }, []);

  const uploadImageFile = useCallback(async (file: File) => {
    if (!loadedPath) {
      toast.error('请先加载一个 Markdown 文件，再粘贴图片');
      return;
    }
    setUploading(true);
    try {
      const payload = await studioApi.uploadImage(loadedPath, file).then((value) => value as unknown as StudioUploadImagePayload);
      insertAtCursor(payload.markdown);
      toast.success(`图片已写入 ${payload.path}`);
    } catch (error) {
      toast.error(`图片上传失败: ${errorMessage(error)}`);
    } finally {
      setUploading(false);
    }
  }, [insertAtCursor, loadedPath]);

  const onPasteCapture = (event: React.ClipboardEvent<HTMLDivElement>) => {
    const items = event.clipboardData?.items;
    if (!items) return;
    let imageFile: File | null = null;
    for (let index = 0; index < items.length; index += 1) {
      const item = items[index];
      if (item.type.startsWith('image/')) {
        imageFile = item.getAsFile();
        break;
      }
    }
    if (!imageFile) return;
    event.preventDefault();
    void uploadImageFile(uploadableClipboardFile(imageFile));
  };

  return (
    <div className="space-y-5">
      <Card className="overflow-hidden">
        <CardHeader className="border-b border-line bg-elevated/40 pb-3">
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/10 text-accent"><FileText className="h-4 w-4" /></div>
            <div className="min-w-0 flex-1">
              <CardTitle className="text-base">文档快速微调</CardTitle>
              <CardDescription>选择语料内 Markdown；支持 Ctrl+S / Cmd+S 保存，Ctrl+V 粘贴图片到同级 assets。</CardDescription>
            </div>
            {dirty ? <Badge variant="warning">未保存</Badge> : loadedPath ? <Badge variant="success">已同步</Badge> : null}
            {uploading && <Badge variant="secondary"><Loader2 className="mr-1 h-3 w-3 animate-spin" />上传图片</Badge>}
          </div>
        </CardHeader>
        <CardContent className="p-4">
          <div className="flex flex-col gap-2 lg:flex-row">
            <div className="min-w-0 flex-1">
              <Input
                list="studio-edit-file-list"
                value={pathInput}
                onChange={(event) => setPathInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.nativeEvent.isComposing) void loadFile(pathInput);
                }}
                placeholder="02-notes/01-agent-oriented-engineering.md"
                className="font-mono text-xs"
                spellCheck={false}
              />
              <datalist id="studio-edit-file-list">
                {fileCandidates.map((path) => <option key={path} value={path} />)}
              </datalist>
            </div>
            <Button onClick={() => void loadFile(pathInput)} disabled={!pathInput.trim() || loading} variant="outline" className="lg:w-32">
              {loading ? <Loader2 className="animate-spin" /> : <FileSearch />}加载
            </Button>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
            <span>候选来自 notes_tree、track docs 与 Inbox；也可以输入任意语料内 .md 相对路径。</span>
            {loadedPath && <span className="font-mono">mtime: {formatMtime(mtime)}</span>}
            {loadedPath && <span className="font-mono">{formatBytes(byteSize)}</span>}
          </div>
        </CardContent>
      </Card>

      {loadedPath ? (
        <Card className="overflow-hidden">
          <div className="flex flex-wrap items-center gap-2 border-b border-line bg-elevated/40 px-4 py-3">
            <div className="min-w-0 flex-1">
              <div className="truncate font-mono text-sm font-semibold text-foreground" title={loadedPath}>{loadedPath}</div>
              <div className="mt-0.5 text-xs text-muted">编辑区 Ctrl+S / Cmd+S 保存；粘贴图片会自动上传并插入 Markdown。</div>
            </div>
            <Button variant="outline" size="sm" onClick={() => setPreviewVisible((value) => !value)}>
              {previewVisible ? <EyeOff /> : <Eye />}{previewVisible ? '隐藏预览' : '显示预览'}
            </Button>
            <Button size="sm" onClick={() => void saveFile()} disabled={!dirty || saving} className="bg-[#10b981] font-semibold text-white hover:bg-[#0da271]">
              {saving ? <Loader2 className="animate-spin" /> : <Save />}{saving ? '保存中…' : '保存'}
            </Button>
          </div>
          <div className={cn('grid min-h-[560px]', previewVisible && 'xl:grid-cols-2')}>
            <div className={cn('min-w-0', previewVisible && 'border-b border-line xl:border-b-0 xl:border-r')}>
              <div className="flex h-9 items-center justify-between border-b border-line px-3 text-xs text-muted">
                <span className="font-medium uppercase tracking-[0.12em]">Markdown Editor</span>
                <span className="flex items-center gap-1.5"><ImagePlus className="h-3.5 w-3.5 text-accent" />Ctrl+V 粘贴图片</span>
              </div>
              <div className="h-[clamp(560px,calc(100vh-360px),920px)] bg-code" onPasteCapture={onPasteCapture}>
                <CodeMirror
                  ref={editorRef}
                  value={content}
                  onChange={(value) => setContent(value)}
                  extensions={editorExtensions}
                  theme={mode === 'dark' ? oneDark : 'light'}
                  height="100%"
                  placeholder="# 开始微调文档..."
                  className="h-full text-[0.875rem] [&_.cm-editor]:h-full [&_.cm-editor]:outline-none [&_.cm-scroller]:font-mono"
                  basicSetup={{ foldGutter: false }}
                />
              </div>
            </div>
            {previewVisible && (
              <div className="min-w-0">
                <div className="flex h-9 items-center justify-between border-b border-line px-3 text-xs text-muted">
                  <span className="font-medium uppercase tracking-[0.12em]">Live Preview</span>
                  <span>{dirty ? '包含未保存变更' : '与磁盘内容一致'}</span>
                </div>
                <div className="h-[clamp(560px,calc(100vh-360px),920px)] overflow-auto bg-surface p-5">
                  <MarkdownPreview markdown={content} basePath={loadedPath} />
                </div>
              </div>
            )}
          </div>
        </Card>
      ) : (
        <div className="flex min-h-[360px] flex-col items-center justify-center rounded-xl border border-dashed border-line-strong bg-elevated/35 p-8 text-center">
          {loading ? <Loader2 className="mb-3 h-8 w-8 animate-spin text-accent" /> : <FileText className="mb-3 h-8 w-8 text-muted" />}
          <div className="text-sm font-medium text-foreground">{loading ? '正在加载文档…' : '选择或输入一个 Markdown 文件'}</div>
          <p className="mt-2 max-w-md text-xs leading-6 text-muted">文件加载后，这里会出现左侧 CodeMirror 编辑器与右侧实时渲染预览。通过 ?file=相对路径 打开 Studio 时会自动进入此标签页。</p>
        </div>
      )}
    </div>
  );
}
