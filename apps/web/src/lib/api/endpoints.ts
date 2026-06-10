export const endpoints = {
  health: "/api/health",
  login: "/api/auth/login",
  me: "/api/auth/me",
  projects: "/api/projects",
  project: (projectId: string) => `/api/projects/${projectId}`,
  prompts: "/api/prompts",
  prompt: (templateId: string) => `/api/prompts/${templateId}`,
  providers: "/api/ai/providers",
  models: "/api/ai/models",
  usage: "/api/ai/usage",
  tasks: "/api/tasks",
  task: (jobId: string) => `/api/tasks/${jobId}`,
  taskEvents: (jobId: string) => `/api/tasks/${jobId}/events`,
  taskCancel: (jobId: string) => `/api/tasks/${jobId}/cancel`,
  taskRetry: (jobId: string) => `/api/tasks/${jobId}/retry`,
  designEntities: (projectId: string, entityType: string) =>
    `/api/projects/${projectId}/design/${entityType}`,
  designEntity: (projectId: string, entityType: string, entityId: string) =>
    `/api/projects/${projectId}/design/${entityType}/${entityId}`,
  generateArtifacts: (projectId: string, artifactType: string) =>
    `/api/projects/${projectId}/generate/${artifactType}`,
  generateTasks: (projectId: string, artifactType: string) =>
    `/api/projects/${projectId}/generate/${artifactType}/tasks`,
  chapters: (projectId: string) => `/api/projects/${projectId}/chapters`,
  chapter: (projectId: string, chapterId: string) =>
    `/api/projects/${projectId}/chapters/${chapterId}`,
  chapterVersions: (projectId: string, chapterId: string) =>
    `/api/projects/${projectId}/chapters/${chapterId}/versions`,
  chapterGenerate: (projectId: string, chapterId: string) =>
    `/api/projects/${projectId}/chapters/${chapterId}/generate`,
  chapterRewrite: (projectId: string, chapterId: string) =>
    `/api/projects/${projectId}/chapters/${chapterId}/rewrite`,
  chapterVersionRestore: (projectId: string, chapterId: string, versionId: string) =>
    `/api/projects/${projectId}/chapters/${chapterId}/versions/${versionId}/restore`,
  contextPackages: (projectId: string) => `/api/projects/${projectId}/context/packages`,
  contextPackage: (projectId: string, contextId: string) =>
    `/api/projects/${projectId}/context/packages/${contextId}`,
  factSnapshots: (projectId: string) => `/api/projects/${projectId}/facts/snapshots`,
  validationResults: (projectId: string) => `/api/projects/${projectId}/validation/results`,
  indexRebuild: (projectId: string) => `/api/projects/${projectId}/index/rebuild`,
  indexItems: (projectId: string) => `/api/projects/${projectId}/index/items`,
  agentRuns: "/api/agent/runs",
  agentRun: (runId: string) => `/api/agent/runs/${runId}`,
  agentRunEvents: (runId: string) => `/api/agent/runs/${runId}/events`,
  agentRunCancel: (runId: string) => `/api/agent/runs/${runId}/cancel`,
  agentRunMessages: (runId: string) => `/api/agent/runs/${runId}/messages`,
  agentToolCallConfirm: (runId: string, toolCallId: string) =>
    `/api/agent/runs/${runId}/tool-calls/${toolCallId}/confirm`,
  agentToolCallReject: (runId: string, toolCallId: string) =>
    `/api/agent/runs/${runId}/tool-calls/${toolCallId}/reject`
};
