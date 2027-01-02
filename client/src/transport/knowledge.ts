import * as api from "./generated";
import { authorized, authorizedRead } from "./session";

export type { Content, Link } from "./generated";
export type DocumentRow = {
  markdown_edit:number|null; accepted_sequence:number|null; stale?: boolean; held: boolean; filename?: string; accepted: string | null; id: string; title: string; number: string; issuer: string; revision: string;
  sequence: number; created_at: string; reviewed_at: string | null; published: string | null;
};
export type Edition = {
  id: string; revision: string; sequence: number; approved: boolean;
  blocks: {page: number; markdown: string; bounds: number[]}[];
  stale: boolean; state: string;
  note?: string; method: string; content: api.Content; boxes: number[][];
  history: { revision: string; sequence: number; created_at: string; reviewed_at: string | null }[];
};
export type Schema = {
  version:string; nodes:Record<string,string>; links:string[]; paths:[string,string,string][];
  proposal:unknown; content:unknown; sections:Record<string,string>;
};
export type Vertex = {id:string; label:string; title:string; subtitle?:string; owner?:string; since?:string; page?:number; props?:Record<string,string|number>};
export type Edge = {item:Vertex; kind:string; outgoing:boolean; description?:string};
export type Neighborhood = {
  hits:Vertex[]; more:boolean; center:Vertex|null; edges:Edge[]; more_edges?:boolean;
  totals:{nodes:number; edges:number; documents:number; units:number; versions:number};
  source?:{document_id:string;revision:string;unit:number;number:string;page:number};
};

export type Job = {
  nodes:number|null; edges:number|null; embedded:number|null; reused:number|null;
  restoring:boolean; failed_step:string|null; progress:string;
  release_id: string; state: api.BuildJob["state"]; available: boolean; created_at: string;
  revisions: Record<string, {id: string; title: string; number: string; sequence: number}> | null;
  base: string | null; incompatible: boolean;
  errors: {code: string; record: number | null}[] | null;
};
export type Library = { imports: {id: string; name: string; state: "queued" | "reading" | "suggesting" | "failed"; note?: string}[]; documents: DocumentRow[]; jobs: Job[] };

export function knowledge(sid: string) {
  type Action = (opts: { auth: string; throwOnError: true; signal: AbortSignal }) => Promise<{data: unknown}>;
  function read<T>(action: Action, signal?: AbortSignal) {
    const timeout = AbortSignal.timeout(65000);
    const combined = signal ? AbortSignal.any([signal,timeout]) : timeout;
    return authorizedRead(sid, async auth => (await action({auth, signal:combined, throwOnError:true})).data as T);
  }
  function send<T>(action: Action) {
    return authorized(sid, async auth => (await action({ auth, signal: AbortSignal.timeout(65000), throwOnError: true })).data as T);
  }
  return {
    schema: (signal:AbortSignal) => read<Schema>(api.knowledgeSchema,signal),
    graph: (release:string,query:api.KnowledgeGraphData["query"],signal:AbortSignal) =>
      read<Neighborhood>(o=>api.knowledgeGraph({...o,path:{release},query}),signal),
    library: (signal:AbortSignal) => read<Library>(api.knowledgeLibrary,signal),
    progress: (signal:AbortSignal) => read<api.KnowledgeProgressResponse>(api.knowledgeProgress,signal),
    revisions: (release:string,signal:AbortSignal) =>
      read<NonNullable<Job["revisions"]>>(o=>api.releaseRevisions({...o,path:{release}}),signal),
    preview: (body: string) => read<string>(o => api.previewMarkdown({...o, body})),
    upload: (body: File, revision?: string, auto = true) => {
      if (body.size > 32_000_000) throw new Error("Gói bản trích vượt quá 32 MB.");
      return send<{id:string}>(o => api.uploadDocument({ ...o, body, query:{name:body.name,revision,auto} }));
    },
    retry: (job:string) => send(o => api.retryImport({...o,path:{job}})),
    export: (document_id:string,revision:string) => read<api.Package>(o => api.exportDocument({...o,path:{document_id},query:{revision}})),
    document: (document_id: string, revision?: string, signal?:AbortSignal) => read<Edition>(o => api.getDocument({ ...o, path: { document_id }, query: { revision } }),signal),
    page: (document_id: string, page: number, signal:AbortSignal) => read<string>(o => api.documentPage({ ...o, path: { document_id, page } }),signal),
    edit: (document_id: string, body: api.EditDocumentData["body"]) => send<Edition>(o => api.editDocument({ ...o, path: { document_id }, body })),
    approve: (document_id: string, revision: string) => send<Edition>(o => api.approveDocument({ ...o, path: { document_id }, body: { revision, public: true } })),
    prepare: (body: api.Prepare) => send(o => api.prepareKnowledge({ ...o, body })),
    release: (release_id: string, action: "approveRelease" | "activateRelease" | "rollbackRelease") =>
      send(o => api[action]({ ...o, path: { release_id } })),
  };
}
