import * as api from "./generated";
import { authorizedChat, authorizedRead } from "./session";

export type { ModelEditWritable, ModelSettings, ModelStatus } from "./generated";

export function readModels(sid: string) {
  return authorizedRead(sid, async auth => (await api.getModelSettings({
    auth, signal: AbortSignal.timeout(15000), throwOnError: true,
  })).data);
}

export function testModel(sid: string, body: api.ModelEditWritable, apply: boolean) {
  return authorizedChat(sid, async auth => {
    const options = { auth, body, signal: AbortSignal.timeout(120000), throwOnError: true as const };
    if (apply) return (await api.applyModelSettings(options)).data;
    await api.checkModelSettings(options);
  });
}
