import * as api from "./generated";
import { authorized } from "./session";

export type { Content, Link } from "./generated";
export type DocumentRow = {
  stale?: boolean; held: boolean; filename?: string; accepted: string | null; id: string; title: string; number: string; issuer: string; revision: string;
  sequence: number; created_at: string; reviewed_at: string | null; published: string | null;
};
export type Edition = {
  id: string; revision: string; sequence: number; approved: boolean;
  blocks: {page: number; markdown: string; bounds: number[]}[];
  stale: boolean; state: string;
  note?: string; method: string; content: api.Content; boxes: number[][];
  history: { revision: string; sequence: number; created_at: string; reviewed_at: string | null }[];
};
export type Job = {
  release_id: string; state: api.BuildJob["state"]; available: boolean; created_at: string;
  revisions: Record<string, {id: string; title: string; number: string; sequence: number}> | null;
  base: string | null; incompatible: boolean;
  errors: {code: string; record: number | null}[] | null;
};
export type Library = { imports: {id: string; name: string; state: "queued" | "reading" | "suggesting" | "failed"; note?: string}[]; documents: DocumentRow[]; jobs: Job[] };

export function knowledge(sid: string) {
  function send<T>(action: (opts: { auth: string; throwOnError: true; signal: AbortSignal }) => Promise<{data: unknown}>) {
    return authorized(sid, async auth => (await action({ auth, signal: AbortSignal.timeout(65000), throwOnError: true })).data as T);
  }
  return {
    library: () => send<Library>(o => api.knowledgeLibrary(o)),
    preview: (body: string) => send<string>(o => api.previewMarkdown({...o, body})),
    upload: (body: File, revision?: string, auto = true) => send<{id:string}>(o => api.uploadDocument({ ...o, body, query:{name:body.name,revision,auto} })),
    retry: (job:string) => send(o => api.retryImport({...o,path:{job}})),
    export: (document_id:string,revision:string) => send<api.Package>(o => api.exportDocument({...o,path:{document_id},query:{revision}})),
    document: (document_id: string, revision?: string) => send<Edition>(o => api.getDocument({ ...o, path: { document_id }, query: { revision } })),
    page: (document_id: string, page: number) => send<string>(o => api.documentPage({ ...o, path: { document_id, page } })),
    edit: (document_id: string, body: api.EditDocumentData["body"]) => send<Edition>(o => api.editDocument({ ...o, path: { document_id }, body })),
    approve: (document_id: string, revision: string) => send<Edition>(o => api.approveDocument({ ...o, path: { document_id }, body: { revision, public: true } })),
    prepare: (body: api.Prepare) => send(o => api.prepareKnowledge({ ...o, body })),
    release: (release_id: string, action: "approveRelease" | "activateRelease" | "rollbackRelease") =>
      send(o => api[action]({ ...o, path: { release_id } })),
  };
}
