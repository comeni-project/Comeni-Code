// Generated from apps/api/openapi.json by `npm run api-types`. Do not edit (M0 part 7 spec, P7.2).
export type AnswerKind = "choice" | "number" | "sequence" | "order" | "figure";
export type CalloutKind = "misconception" | "caveat" | "convention";
/**
 * T10.1's five. A level describes a node, never a learner.
 */
export type Level = "first-steps" | "foundations" | "introductory" | "intermediate" | "advanced";
export type Display = "embed" | "link";
export type ResourceKind = "video" | "reading" | "tutorial" | "exercise";
export type DraftState = "open" | "submitted" | "approved" | "landed" | "discarded";
/**
 * In rank order: each role includes the ones before it.
 */
export type Role = "author" | "reviewer" | "operator";
export type LandingState = "pending" | "refused" | "open" | "failed" | "merged" | "closed";

export interface ApiSchemas {
  AISettingsOut: AISettingsOut;
  AcceptProposalIn: AcceptProposalIn;
  AccountOut: AccountOut;
  AddFigureIn: AddFigureIn;
  AnswerIn: AnswerIn;
  AnswerKind: AnswerKind;
  AnswerOut: AnswerOut;
  AppliedProposalOut: AppliedProposalOut;
  ApproveIn: ApproveIn;
  AssignWorkIn: AssignWorkIn;
  AssignmentIn: AssignmentIn;
  AssistantActionOut: AssistantActionOut;
  AssistantFailure: AssistantFailure;
  AssistantSessionCreateIn: AssistantSessionCreateIn;
  AssistantSessionListOut: AssistantSessionListOut;
  AssistantSessionOut: AssistantSessionOut;
  AssistantTurnIn: AssistantTurnIn;
  AssistantTurnOut: AssistantTurnOut;
  BatchIn: BatchIn;
  BlockIn: BlockIn;
  BuildOut: BuildOut;
  BulkIn: BulkIn;
  CallOut: CallOut;
  CalloutBlockOut: CalloutBlockOut;
  CalloutKind: CalloutKind;
  CheckOut: CheckOut;
  ChecklistOut: ChecklistOut;
  CommonsIn: CommonsIn;
  ConnectIn: ConnectIn;
  ConnectionChangeIn: ConnectionChangeIn;
  ConnectionIn: ConnectionIn;
  ConnectionOut: ConnectionOut;
  ContentRequestOut: ContentRequestOut;
  CreateProposalIn: CreateProposalIn;
  CreditOut: CreditOut;
  DecisionIn: DecisionIn;
  DecisionOut: DecisionOut;
  Display: Display;
  DraftNodeOut: DraftNodeOut;
  DraftOut: DraftOut;
  DraftState: DraftState;
  DraftSummaryOut: DraftSummaryOut;
  DraftingFailure: DraftingFailure;
  EarlierOut: EarlierOut;
  EvaluationOut: EvaluationOut;
  EvaluationPartOut: EvaluationPartOut;
  EvaluationScoreOut: EvaluationScoreOut;
  EventOut: EventOut;
  EvidenceRefusedOut: EvidenceRefusedOut;
  ExamIn: ExamIn;
  ExamOptionOut: ExamOptionOut;
  ExamPoolOut: ExamPoolOut;
  ExamQuestionIn: ExamQuestionIn;
  ExamQuestionOut: ExamQuestionOut;
  ExampleBlockOut: ExampleBlockOut;
  ExploreOut: ExploreOut;
  ExploreTopicOut: ExploreTopicOut;
  FieldsIn: FieldsIn;
  FigureAssociationIn: FigureAssociationIn;
  FigureBlockOut: FigureBlockOut;
  FigureOut: FigureOut;
  FigureSourceOut: FigureSourceOut;
  FigureTextIn: FigureTextIn;
  FileChangeOut: FileChangeOut;
  FilesOut: FilesOut;
  GivenIn: GivenIn;
  GoalSuggestIn: GoalSuggestIn;
  HealthOut: HealthOut;
  ImageBlockOut: ImageBlockOut;
  ImageRecordIn: ImageRecordIn;
  ImageRecordOut: ImageRecordOut;
  IndexOut: IndexOut;
  InsertBlockIn: InsertBlockIn;
  InviteIn: InviteIn;
  InviteOut: InviteOut;
  ItemOut: ItemOut;
  JudgePartOut: JudgePartOut;
  JudgeScoreOut: JudgeScoreOut;
  KitMistakeOut: KitMistakeOut;
  LandingEntryOut: LandingEntryOut;
  LandingIn: LandingIn;
  LandingOut: LandingOut;
  LandingState: LandingState;
  LearnerProblemOut: LearnerProblemOut;
  Level: Level;
  LinkIn: LinkIn;
  LinkOut: LinkOut;
  LinkTargetOut: LinkTargetOut;
  LinksIn: LinksIn;
  MappedMistakeOut: MappedMistakeOut;
  MathBlockOut: MathBlockOut;
  MeOut: MeOut;
  MemberOut: MemberOut;
  Message: Message;
  MoveBlockIn: MoveBlockIn;
  NamedTrackOut: NamedTrackOut;
  NeedProposal: NeedProposal;
  NeighbourOut: NeighbourOut;
  NewNodeIn: NewNodeIn;
  NodeOut: NodeOut;
  NodeProblemOut: NodeProblemOut;
  OpenIn: OpenIn;
  OptionIn: OptionIn;
  OptionOut: OptionOut;
  PageOut: PageOut;
  PartScore: PartScore;
  PendingInviteOut: PendingInviteOut;
  PersonUsageOut: PersonUsageOut;
  ProblemBlockOut: ProblemBlockOut;
  ProblemIn: ProblemIn;
  ProblemKitOut: ProblemKitOut;
  ProblemOut: ProblemOut;
  ProposalOut: ProposalOut;
  ProviderOut: ProviderOut;
  PublishTrackIn: PublishTrackIn;
  QuestionChecksOut: QuestionChecksOut;
  QuestionKitOut: QuestionKitOut;
  QuestionOut: QuestionOut;
  QueueKeyOut: QueueKeyOut;
  QueuedDraftOut: QueuedDraftOut;
  ReadyDraftOut: ReadyDraftOut;
  ReceiptOut: ReceiptOut;
  RefusedOut: RefusedOut;
  RegionChoiceOut: RegionChoiceOut;
  RegionOut: RegionOut;
  RegionTargetIn: RegionTargetIn;
  RenameIn: RenameIn;
  RequestFacetsOut: RequestFacetsOut;
  RequestIn: RequestIn;
  RequestOut: RequestOut;
  RequestRegionIn: RequestRegionIn;
  RequestsOut: RequestsOut;
  ResourceIn: ResourceIn;
  ResourceKind: ResourceKind;
  ResourceOut: ResourceOut;
  ResourcesIn: ResourcesIn;
  ResultOut: ResultOut;
  ReviewContentOut: ReviewContentOut;
  ReviewFieldsOut: ReviewFieldsOut;
  ReviewItemOut: ReviewItemOut;
  ReviewOut: ReviewOut;
  ReviewQuestionOut: ReviewQuestionOut;
  RevisionOut: RevisionOut;
  Role: Role;
  RoleIn: RoleIn;
  RouteBundleOut: RouteBundleOut;
  RouteClaimOut: RouteClaimOut;
  RouteOut: RouteOut;
  RouteTextOut: RouteTextOut;
  SavedOut: SavedOut;
  SearchOut: SearchOut;
  SendBackIn: SendBackIn;
  SendSkeletonIn: SendSkeletonIn;
  SequenceBlockOut: SequenceBlockOut;
  SideCardOut: SideCardOut;
  SignInOut: SignInOut;
  SignInStateOut: SignInStateOut;
  SiteIn: SiteIn;
  SiteOut: SiteOut;
  SiteUsageOut: SiteUsageOut;
  SkeletonIn: SkeletonIn;
  SkeletonOut: SkeletonOut;
  SkeletonReply: SkeletonReply;
  SkeletonScoreOut: SkeletonScoreOut;
  SourceIn: SourceIn;
  SpanOut: SpanOut;
  StartWorkIn: StartWorkIn;
  StopOut: StopOut;
  StoredOut: StoredOut;
  StubMapping: StubMapping;
  StubProposal: StubProposal;
  StudioExamQuestionOut: StudioExamQuestionOut;
  StudioFigureOut: StudioFigureOut;
  StudioOptionOut: StudioOptionOut;
  StudioQuestionOut: StudioQuestionOut;
  StudioResourceOut: StudioResourceOut;
  SubmitIn: SubmitIn;
  TeamMemberOut: TeamMemberOut;
  TextBlockOut: TextBlockOut;
  TextContextOut: TextContextOut;
  TextDecisionIn: TextDecisionIn;
  TopicPoolOut: TopicPoolOut;
  TryBlockOut: TryBlockOut;
  TryQuestionIn: TryQuestionIn;
  UpdateBlockIn: UpdateBlockIn;
  UsageOut: UsageOut;
  VariantsIn: VariantsIn;
  VariantsOut: VariantsOut;
  VerdictIn: VerdictIn;
  VerdictsIn: VerdictsIn;
  VerifyOut: VerifyOut;
  WeaveReviewOut: WeaveReviewOut;
  WorkItemOut: WorkItemOut;
  WorkerOut: WorkerOut;
}
export interface AISettingsOut {
  chatgpt_ready: boolean;
  connections: ConnectionOut[];
  settings_key_ready: boolean;
  sites: SiteOut[];
}
export interface ConnectionOut {
  endpoint: string;
  id: number;
  key: string | null;
  kind: "chatgpt" | "self-hosted" | "hosted" | "env";
  locked: boolean;
  models: string[];
  name: string;
  status: string;
  tested_at: string | null;
}
export interface SiteOut {
  cap: number | null;
  connection: number | null;
  default_cap: number | null;
  key: string;
  label: string;
  locked: boolean;
  max_redrafts: number;
  minimum_score: number;
  model: string;
  problem: string | null;
  reasoning_effort: string;
  refused: string;
  same_as_default: boolean;
  temperature: number | null;
  timeout: number | null;
  who: string;
  wired: "M5" | "M7" | "ready";
}
export interface AcceptProposalIn {
  based_on: number;
  resolutions?: {
    [k: string]: unknown;
  };
}
export interface AccountOut {
  created_at: string;
  email: string;
  methods: string[];
  name: string;
  role: string;
}
/**
 * A new figure: its whole file (`text`, from the composer, M6CO.2), or a `component` and
 * `alt` for its starter; never both. Its block's caption either way. Placed at `at` in the
 * body, or made for a `question` it answers instead, with no block (M6.6b spec, M6FA.7).
 */
export interface AddFigureIn {
  ai_proposal?: FigureAssociationIn | null;
  alt?: string | null;
  at?: number | null;
  caption?: string;
  component?: string | null;
  question?: string | null;
  revision: number;
  text?: string | null;
}
export interface FigureAssociationIn {
  copy_digest: string;
  proposal_id: string;
  resolutions?: {
    [k: string]: unknown;
  };
}
/**
 * A learner's answer (M6LP.4). The seed is digits, as a JSON number loses them past 2**53.
 */
export interface AnswerIn {
  answer: string;
  seed: string;
  version: string;
}
/**
 * The kit's verdict: never the answer; the rationale only when right (M6LP.4).
 */
export interface AnswerOut {
  callouts: string[];
  rationale: string | null;
  right: boolean;
  said: string;
}
export interface AppliedProposalOut {
  draft: DraftOut;
  proposal: ProposalOut;
  warnings: ProblemOut[];
}
/**
 * The node, or null with `problems` when its latest revision no longer reads against the
 * index's registries (#173).
 */
export interface DraftOut {
  base_digest: string;
  contributors: MemberOut[];
  folder: string;
  landing?: string | null;
  node: DraftNodeOut | null;
  node_id: string;
  problems: ProblemOut[];
  public_id: string;
  requests?: RequestsOut | null;
  revision: number;
  state: DraftState;
  submitted_revision: number | null;
}
/**
 * A member, named by public id; the integer key never leaves the database (M4A.1).
 */
export interface MemberOut {
  email: string;
  name: string;
  public_id: string;
  role: string;
}
export interface DraftNodeOut {
  blocks: (
    | TextBlockOut
    | TryBlockOut
    | CalloutBlockOut
    | SequenceBlockOut
    | MathBlockOut
    | ExampleBlockOut
    | ImageBlockOut
    | FigureBlockOut
    | ProblemBlockOut
  )[];
  claim: string;
  exam: StudioExamQuestionOut[];
  figures?: StudioFigureOut[];
  goes_deeper: LinkOut[];
  images?: ImageRecordOut[];
  level: Level;
  minutes: number;
  needs: LinkOut[];
  problem?: NodeProblemOut | null;
  provenance?: {
    [k: string]: unknown;
  } | null;
  questions: StudioQuestionOut[];
  region: string;
  related: LinkOut[];
  resources: StudioResourceOut[];
  title: string;
}
export interface TextBlockOut {
  kind: "text";
  markdown: string;
}
/**
 * Where a try question sits; the question itself is in `questions`.
 */
export interface TryBlockOut {
  kind: "try";
  question: string;
}
export interface CalloutBlockOut {
  callout: CalloutKind;
  kind: "callout";
  markdown: string;
  title: string;
}
/**
 * DNA, RNA or protein letters, drawn in groups of ten (M4.8c spec, M4Q.2).
 */
export interface SequenceBlockOut {
  kind: "sequence";
  letters: string;
}
/**
 * A display formula in TeX (M6.2 spec, M6MX.1).
 */
export interface MathBlockOut {
  kind: "math";
  tex: string;
}
/**
 * A worked example: its title and Markdown (M6MX.2).
 */
export interface ExampleBlockOut {
  kind: "example";
  markdown: string;
  title: string;
}
/**
 * An image from the node's images/ folder, and its caption (M6.3 spec, M6IM.1).
 */
export interface ImageBlockOut {
  caption: string;
  file: string;
  kind: "image";
}
/**
 * A figure from the node's figures/ folder, by its stem, and its caption (M6.4 spec, M6FG.1);
 * the page joins it to the node's figures by stem, as images are joined to their records.
 */
export interface FigureBlockOut {
  caption: string;
  file: string;
  kind: "figure";
}
/**
 * Where the node's problem sits (M6PR.3); the problem itself is the node's `problem`.
 */
export interface ProblemBlockOut {
  kind: "problem";
}
/**
 * An exam question as the builder edits it (M4Q.5): its stem as blocks and as the text the
 * file holds, and whether the live index holds it unchanged.
 */
export interface StudioExamQuestionOut {
  accept: string[];
  answer: number | string | null;
  claim: string;
  exact: boolean;
  id: string;
  kind: AnswerKind;
  level: Level | null;
  options: StudioOptionOut[] | null;
  rationale: string;
  state: "approved" | "draft";
  stem: (
    | TextBlockOut
    | TryBlockOut
    | CalloutBlockOut
    | SequenceBlockOut
    | MathBlockOut
    | ExampleBlockOut
    | ImageBlockOut
    | FigureBlockOut
    | ProblemBlockOut
  )[];
  stem_text: string;
  steps: string[] | null;
  title: string;
  tolerance: number | null;
  unit: string;
  variants?: VariantsOut | null;
}
export interface StudioOptionOut {
  figure?: string | null;
  misconception: string;
  plain: boolean;
  right: boolean;
  text: string;
}
/**
 * The kit a question is drawn by, and the params it draws within (M8.6 spec, V1).
 */
export interface VariantsOut {
  kit: string;
  params: {
    [k: string]: unknown;
  };
}
/**
 * A figure as the workbench edits it: read, and its file's text as written (M6FG.5).
 */
export interface StudioFigureOut {
  alt: string;
  component: string;
  data: {
    [k: string]: unknown;
  };
  derived: {
    [k: string]: unknown;
  };
  interact?: {
    [k: string]: unknown;
  } | null;
  source: FigureSourceOut | null;
  stem: string;
  text: string;
}
/**
 * Where a figure's data came from, when it came from elsewhere (M6FG.1).
 */
export interface FigureSourceOut {
  title: string;
  url: string | null;
}
export interface LinkOut {
  node: string;
  reason: string;
}
/**
 * An image's credit, as node.yaml records it (M6IM.1).
 */
export interface ImageRecordOut {
  alt: string;
  author: string;
  file: string;
  licence: string;
  source: string | null;
}
/**
 * A node's problem as Studio edits it (M6PR.6): its file as written, and what the page shows
 * of it (M6LP.5), the sample computed from its seed. No version: a draft is in no index. The
 * rationale and which mistake names which callout are for Review (M6PB.6), never a learner.
 */
export interface NodeProblemOut {
  callouts: string[];
  given: string;
  hints: string[];
  kit: string;
  mistakes: MappedMistakeOut[];
  rationale: string;
  returns: string;
  rung: number;
  sample_dataset: string;
  sample_output: string;
  size: number;
  statement: string;
  text: string;
  title: string;
}
export interface MappedMistakeOut {
  callout: string;
  name: string;
}
/**
 * A try question; `options` for a choice, `answer` with unit and tolerance for a number, or
 * as text with `accept` and `exact` for a sequence; `steps` for an order (M4Q.5).
 */
export interface StudioQuestionOut {
  accept: string[];
  answer: number | string | null;
  ask: string;
  exact: boolean;
  figure?: string | null;
  hints: string[];
  id: string;
  kind: AnswerKind;
  options: StudioOptionOut[] | null;
  rationale: string;
  steps: string[] | null;
  tolerance: number | null;
  unit: string;
}
export interface StudioResourceOut {
  covers: string;
  display: Display;
  kind: ResourceKind;
  level: Level;
  licence: string;
  part: string;
  provider: string;
  url: string;
  video: string;
}
/**
 * One problem, as `code-schema validate` reports it; `text` is its printed line.
 */
export interface ProblemOut {
  code: string;
  field: string | null;
  file: string;
  line: number | null;
  message: string;
  question?: string | null;
  text: string;
}
/**
 * The last send back, while the draft has not been submitted again (M4.9a spec, M4V.4).
 */
export interface RequestsOut {
  at: string;
  by: MemberOut | null;
  items: RequestOut[];
  reason: string;
}
export interface RequestOut {
  key: string;
  kind: string;
  note: string;
  now: string | null;
}
export interface ProposalOut {
  accepted_revision: number | null;
  base_revision: number;
  candidate: {
    [k: string]: unknown;
  } | null;
  candidates: {
    [k: string]: unknown;
  }[];
  code: string;
  conflicts: {
    [k: string]: unknown;
  }[];
  copy_digest: string;
  created_at: string;
  current: {
    [k: string]: unknown;
  };
  detail: string;
  evaluations: EvaluationOut[];
  findings: {
    [k: string]: unknown;
  }[];
  instruction: string;
  kind: "block" | "resource" | "figure";
  public_id: string;
  raw: {
    [k: string]: unknown;
  } | null;
  receipt: {
    [k: string]: unknown;
  } | null;
  sources: {
    [k: string]: unknown;
  }[];
  state: "queued" | "running" | "ready" | "refused" | "failed" | "accepted" | "discarded";
  target: string;
}
export interface EvaluationOut {
  candidate: {
    [k: string]: unknown;
  };
  detail: string;
  draft_call_id: number;
  judge_call_id: number | null;
  judge_model?: string | null;
  judge_settings?: {
    [k: string]: unknown;
  } | null;
  number: number;
  score: EvaluationScoreOut | null;
  score_value: {
    [k: string]: unknown;
  };
}
export interface EvaluationScoreOut {
  overall: number;
  parts: {
    [k: string]: EvaluationPartOut;
  };
  version: string;
}
export interface EvaluationPartOut {
  reason: string;
  score: number;
}
export interface ApproveIn {
  reason?: string;
  revision: number;
}
export interface AssignWorkIn {
  assignee?: string | null;
  /**
   * @minItems 1
   * @maxItems 50
   */
  items: [AssignmentIn, ...AssignmentIn[]];
  role?: "writer" | "reviewer";
}
export interface AssignmentIn {
  identity: string;
  version: number;
}
export interface AssistantActionOut {
  code: string;
  detail: string;
  instruction: string;
  number: number;
  proposal_id: string | null;
  proposal_state: string | null;
  target: string;
}
export interface AssistantFailure {
  code: string;
  detail: string;
}
export interface AssistantSessionCreateIn {
  draft_id: string;
}
export interface AssistantSessionListOut {
  created_at: string;
  draft_id: string;
  node_id: string;
  public_id: string;
  turn_count: number;
  updated_at: string;
}
export interface AssistantSessionOut {
  created_at: string;
  draft_id: string;
  node_id: string;
  public_id: string;
  revision: number;
  turns: AssistantTurnOut[];
}
export interface AssistantTurnOut {
  actions: AssistantActionOut[];
  answer: string;
  code: string;
  created_at: string;
  number: number;
  request_id: string;
  state: "running" | "ready" | "refused" | "failed";
  user_text: string;
}
export interface AssistantTurnIn {
  request_id: string;
  text: string;
}
export interface BatchIn {
  entries: unknown[];
}
/**
 * A block as the node's JSON shows it: `text` (markdown), `try` (question), `callout`
 * (callout, title, markdown), `sequence` (letters), `math` (tex) or `example` (title,
 * markdown).
 */
export interface BlockIn {
  callout?: string;
  caption?: string;
  file?: string;
  kind: "text" | "try" | "callout" | "sequence" | "math" | "example" | "image" | "figure";
  letters?: string;
  markdown?: string;
  question?: string;
  tex?: string;
  title?: string;
}
export interface BuildOut {
  commit: string;
  created_at: string;
  digest: string;
  node_count: number;
  outcome: string;
  problems: string[];
}
export interface BulkIn {
  /**
   * @minItems 1
   * @maxItems 50
   */
  decisions: [DecisionIn, ...DecisionIn[]];
}
export interface DecisionIn {
  action: "accept" | "decline" | "merge" | "snooze" | "resume";
  identity: string;
  node_id?: string;
  reason?: string;
  target_request?: string | null;
  until?: string | null;
  version: number;
}
export interface CallOut {
  at: string;
  code: string;
  duration_ms: number;
  model: string;
  outcome: string;
  site: string;
  tokens: number;
  who: string;
}
export interface CheckOut {
  duration_ms: number;
  name: string;
  status: "ok" | "down";
}
/**
 * The checklist, the problems behind it and each exam question's checks, so Checks is one
 * request (M4K.6, M4P.4).
 */
export interface ChecklistOut {
  items: ItemOut[];
  passed: boolean;
  problems?: ProblemOut[];
  questions?: QuestionChecksOut[];
}
export interface ItemOut {
  detail: string;
  passed: boolean;
  rule: string;
}
/**
 * One exam question's checks (M4P.4).
 */
export interface QuestionChecksOut {
  id: string;
  items: ItemOut[];
}
export interface CommonsIn {
  alt: string;
  at: number;
  caption: string;
  link: string;
  revision: number;
}
/**
 * Goals only: a learner's known nodes are never sent (decisions spec D1).
 */
export interface ConnectIn {
  /**
   * @minItems 1
   * @maxItems 3
   */
  goals: [string] | [string, string] | [string, string, string];
}
export interface ConnectionChangeIn {
  endpoint?: string | null;
  key?: string | null;
  name?: string | null;
}
export interface ConnectionIn {
  endpoint?: string;
  key?: string | null;
  kind: "self-hosted" | "hosted";
  name: string;
}
export interface ContentRequestOut {
  asked: number;
  blocked_routes: string[][];
  created_at: string;
  decisions: DecisionOut[];
  description: string;
  earlier: EarlierOut | null;
  grouping_state: string;
  merged_node_id: string;
  merged_request: string | null;
  proposal: {
    [k: string]: unknown;
  };
  public_id: string;
  region: string;
  request_type: string;
  snoozed_until: string | null;
  state: string;
  submission_notes: string[];
  suggestions: {
    [k: string]: unknown;
  }[];
  title: string;
  updated_at: string;
  version: number;
}
export interface DecisionOut {
  action: string;
  actor: string;
  created_at: string;
  reason: string;
  version: number;
}
export interface EarlierOut {
  public_id: string;
  reason: string;
  state: string;
}
export interface CreateProposalIn {
  based_on: number;
  /**
   * @maxItems 30
   */
  candidates?: {
    [k: string]: unknown;
  }[];
  copy_digest?: string;
  copy_text?: string | null;
  figure_at?: number | null;
  figure_question?: string | null;
  instruction: string;
  kind: "block" | "resource" | "figure";
  request_id: string;
  /**
   * @maxItems 6
   */
  sources?:
    | []
    | [SourceIn]
    | [SourceIn, SourceIn]
    | [SourceIn, SourceIn, SourceIn]
    | [SourceIn, SourceIn, SourceIn, SourceIn]
    | [SourceIn, SourceIn, SourceIn, SourceIn, SourceIn]
    | [SourceIn, SourceIn, SourceIn, SourceIn, SourceIn, SourceIn];
  target: string;
}
export interface SourceIn {
  excerpt: string;
  id: string;
  licence: string;
  public?: boolean;
  title: string;
  url?: string;
}
/**
 * A Commons file's credit, before it is kept (M6IM.4).
 */
export interface CreditOut {
  author: string;
  file: string;
  licence: string;
  source: string;
  thumb_url: string;
}
export interface DraftSummaryOut {
  base_digest: string;
  contributors: MemberOut[];
  folder: string;
  landing?: string | null;
  node_id: string;
  public_id: string;
  revision: number;
  state: DraftState;
  submitted_revision: number | null;
}
export interface DraftingFailure {
  code: string;
  detail: string;
  findings?: {
    [k: string]: unknown;
  }[];
}
/**
 * One entry of a draft's log (M4R.5).
 */
export interface EventOut {
  answered: number | null;
  at: string;
  blocks: number | null;
  by: MemberOut | null;
  kind: string;
  reason: string;
  revision: number | null;
  self_approved: boolean;
  wrong: number | null;
}
/**
 * CA0115: nothing was kept; `entry` is the batch's index of the entry refused, if one was,
 * so the browser stops resending it (final review).
 */
export interface EvidenceRefusedOut {
  code: string;
  detail: string;
  entry: number | null;
}
export interface ExamIn {
  question: ExamQuestionIn;
  revision: number;
}
export interface ExamQuestionIn {
  accept?: string[];
  answer?: number | string | null;
  claim?: string;
  exact?: boolean;
  id: string;
  kind: AnswerKind;
  level?: Level | null;
  options?: OptionIn[] | null;
  rationale: string;
  stem: BlockIn[];
  steps?: string[] | null;
  title: string;
  tolerance?: number | null;
  unit?: string;
  variants?: VariantsIn | null;
}
/**
 * An option's text, or a figure's stem (M6FA.3): one or the other.
 */
export interface OptionIn {
  figure?: string | null;
  misconception?: string;
  plain?: boolean;
  right?: boolean;
  text?: string;
}
/**
 * A question drawn from a seed: its kit, and the params it draws within (M8.6 spec, V1).
 */
export interface VariantsIn {
  kit: string;
  params: {
    [k: string]: unknown;
  };
}
export interface ExamOptionOut {
  figure?: string | null;
  misconception: string | null;
  right: boolean;
  text: string;
}
/**
 * A node's exam pool, with the figures and images its stems and options place.
 */
export interface ExamPoolOut {
  figures: FigureOut[];
  images: ImageRecordOut[];
  questions: ExamQuestionOut[];
}
/**
 * A figure's file, read: its component, alt text and data, and what its component computes
 * from the data (`derived`, as a track's lanes); a figure block names it by stem (M6FG.5).
 */
export interface FigureOut {
  alt: string;
  component: string;
  data: {
    [k: string]: unknown;
  };
  derived: {
    [k: string]: unknown;
  };
  interact?: {
    [k: string]: unknown;
  } | null;
  source: FigureSourceOut | null;
  stem: string;
}
/**
 * A question of a node's exam pool, its answer included: exam answers are not a secret in v1,
 * so the browser grades (M4E.6, M8.3 P5). Its answer fields are a try question's.
 */
export interface ExamQuestionOut {
  accept: string[];
  answer: number | string | null;
  claim: string;
  exact: boolean;
  id: string;
  kind: AnswerKind;
  level: Level;
  options: ExamOptionOut[] | null;
  rationale: string;
  stem: (
    | TextBlockOut
    | TryBlockOut
    | CalloutBlockOut
    | SequenceBlockOut
    | MathBlockOut
    | ExampleBlockOut
    | ImageBlockOut
    | FigureBlockOut
    | ProblemBlockOut
  )[];
  steps: string[] | null;
  title: string;
  tolerance: number | null;
  unit: string | null;
}
export interface ExploreOut {
  topics: ExploreTopicOut[];
  tracks: NamedTrackOut[];
}
/**
 * A topic as Explore lists it, with the topics it needs, by id (M8.9 spec, X5).
 */
export interface ExploreTopicOut {
  claim: string;
  id: string;
  level: Level;
  minutes: number;
  needs: string[];
  region: RegionOut;
  title: string;
}
export interface RegionOut {
  id: string;
  name: string;
}
export interface NamedTrackOut {
  bundle_id: string;
  goals: string[];
  name: string;
  public_id: string;
}
export interface FieldsIn {
  claim?: string | null;
  level?: Level | null;
  minutes?: number | null;
  region?: string | null;
  revision: number;
  title?: string | null;
}
export interface FigureTextIn {
  ai_proposal?: FigureAssociationIn | null;
  revision: number;
  text: string;
}
export interface FileChangeOut {
  change: string;
  file: string;
}
/**
 * A revision's files, exactly as they would land; `exam_yaml` is empty without a pool.
 */
export interface FilesOut {
  body_md: string;
  exam_yaml: string;
  node_yaml: string;
  number: number;
}
/**
 * An option's index for a choice, a number for a number. Taken as any JSON value, so that
 * `true` or "1" reach the grader and are refused as CA0218, not coerced.
 */
export interface GivenIn {
  given: unknown;
}
export interface GoalSuggestIn {
  query: string;
}
export interface HealthOut {
  ai?: "configured" | "not configured";
  checks: CheckOut[];
  status: "ok" | "down";
}
export interface ImageRecordIn {
  alt: string;
  author: string;
  licence: string;
  revision: number;
  source?: string | null;
}
export interface IndexOut {
  behind: boolean;
  checked_at: string | null;
  follow_seconds: number;
  latest: BuildOut | null;
  live: BuildOut | null;
  main_head: string | null;
  regions: RegionChoiceOut[];
}
export interface RegionChoiceOut {
  id: string;
  name: string;
}
export interface InsertBlockIn {
  at: number;
  block: BlockIn;
  question?: TryQuestionIn | null;
  revision: number;
}
export interface TryQuestionIn {
  accept?: string[];
  answer?: number | string | null;
  ask: string;
  exact?: boolean;
  figure?: string | null;
  hints: string[];
  id: string;
  kind: AnswerKind;
  options?: OptionIn[] | null;
  rationale: string;
  steps?: string[] | null;
  tolerance?: number | null;
  unit?: string;
}
export interface InviteIn {
  email: string;
  role: Role;
}
/**
 * What an invitee sees before signing up.
 */
export interface InviteOut {
  email: string;
  role: string;
}
export interface JudgePartOut {
  reason: string;
  score: number;
}
export interface JudgeScoreOut {
  model: string;
  overall: number;
  parts: {
    [k: string]: JudgePartOut;
  };
  version: string;
}
export interface KitMistakeOut {
  name: string;
  says: string;
}
export interface LandingEntryOut {
  draft: string;
  dropped_code: string;
  dropped_reason: string;
  live: boolean;
  node_id: string;
  revision: number;
}
export interface LandingIn {
  drafts: string[];
}
export interface LandingOut {
  branch: string;
  entries: LandingEntryOut[];
  landed: boolean;
  main_head: string;
  public_id: string;
  pull_number: number | null;
  pull_url: string;
  reason: string;
  started_at: string;
  started_by: MemberOut | null;
  state: LandingState;
}
/**
 * The problem on a learner's page, with the version its datasets are made from (M6LP.2).
 */
export interface LearnerProblemOut {
  callouts: string[];
  given: string;
  hints: string[];
  kit: string;
  returns: string;
  rung: number;
  sample_dataset: string;
  sample_output: string;
  size: number;
  statement: string;
  title: string;
  version: string;
}
export interface LinkIn {
  node: string;
  reason: string;
}
/**
 * A node a link may name: a landed node, or a live draft of a new one (M6.1 spec, M6LD.4).
 */
export interface LinkTargetOut {
  draft: boolean;
  id: string;
  title: string;
}
export interface LinksIn {
  links: LinkIn[];
  revision: number;
}
export interface MeOut {
  evidence_seq?: number | null;
  user: MemberOut | null;
}
/**
 * An error answer: the sentence a person reads, and its diagnostic code (spec M4D.4).
 */
export interface Message {
  code: string;
  detail: string;
}
export interface MoveBlockIn {
  revision: number;
  to: number;
}
export interface NeedProposal {
  reason: string;
  target: string;
}
/**
 * A neighbour as a card: enough for a node page's side panel (L5) without another request.
 */
export interface NeighbourOut {
  id: string;
  level: Level;
  reason: string;
  title: string;
}
export interface NewNodeIn {
  claim: string;
  level: Level;
  minutes: number;
  region: string;
  title: string;
}
export interface NodeOut {
  blocks: (
    | TextBlockOut
    | TryBlockOut
    | CalloutBlockOut
    | SequenceBlockOut
    | MathBlockOut
    | ExampleBlockOut
    | ImageBlockOut
    | FigureBlockOut
    | ProblemBlockOut
  )[];
  claim: string;
  figures?: FigureOut[];
  folder: string;
  goes_deeper: SideCardOut[];
  id: string;
  images?: ImageRecordOut[];
  level: Level;
  minutes: number;
  needed_by: SideCardOut[];
  needs: SideCardOut[];
  problem?: LearnerProblemOut | null;
  provenance?: {
    [k: string]: unknown;
  } | null;
  questions: QuestionOut[];
  region: RegionOut;
  related: SideCardOut[];
  resources: ResourceOut[];
  title: string;
}
/**
 * A neighbour on the node page, with its time: the L5 side column's *level · N min*.
 */
export interface SideCardOut {
  id: string;
  level: Level;
  minutes: number;
  reason: string;
  title: string;
}
/**
 * A try question, its answer included: it is formative, and the page checks it (M3P1.4).
 *
 * `options` for a choice; `answer`, a number with its unit and tolerance or a sequence's text
 * with what else it accepts; `steps` for an order, in the right order — the page shuffles them
 * (M4.8c spec, M4Q.5). An exam question is an `ExamQuestionOut`.
 */
export interface QuestionOut {
  accept: string[];
  answer: number | string | null;
  ask: string;
  exact: boolean;
  figure?: string | null;
  hints: string[];
  id: string;
  kind: AnswerKind;
  options: OptionOut[] | null;
  rationale: string;
  steps: string[] | null;
  tolerance: number | null;
  unit: string | null;
}
export interface OptionOut {
  figure?: string | null;
  right: boolean;
  text: string;
}
/**
 * One entry of the Learn it section (M3P1.2). Our sentence and a link, never their text.
 */
export interface ResourceOut {
  covers: string;
  display: Display;
  kind: ResourceKind;
  level: Level;
  licence: string;
  part: string;
  provider: ProviderOut;
  url: string;
  video: string | null;
}
export interface ProviderOut {
  id: string;
  name: string;
}
/**
 * An indexed node's id; or a new node's id with its first fields.
 */
export interface OpenIn {
  new?: NewNodeIn | null;
  node_id: string;
}
export interface PageOut {
  entries: {
    [k: string]: unknown;
  }[];
  next: number | null;
}
export interface PartScore {
  reason: string;
  score: number;
}
export interface PendingInviteOut {
  email: string;
  expires_at: string;
  public_id: string;
  role: string;
}
export interface PersonUsageOut {
  calls: number;
  name: string;
}
export interface ProblemIn {
  revision: number;
  text: string;
}
/**
 * A problem kit as the builder offers it (M6PB.4).
 */
export interface ProblemKitOut {
  about: string;
  example: {
    [k: string]: unknown;
  };
  mistakes: KitMistakeOut[];
  name: string;
  params_schema: {
    [k: string]: unknown;
  };
  rung: number;
  sample_dataset: string;
  sample_output: string;
}
export interface PublishTrackIn {
  name: string;
}
/**
 * A question kit, as the exam builder offers it (M8.6 spec, V6).
 */
export interface QuestionKitOut {
  about: string;
  example: {
    [k: string]: unknown;
  };
  kind: AnswerKind;
  name: string;
  params_schema: {
    [k: string]: unknown;
  };
  slots: string[];
}
export interface QueueKeyOut {
  answered: boolean | null;
  key: string;
  kind: string;
  label: string;
  score?: number | null;
  score_agreement?: boolean | null;
  verdict: string | null;
}
/**
 * A draft in the review queue (M4.9b spec, M4RS.1): its keys and your verdicts, no content.
 */
export interface QueuedDraftOut {
  contributors: MemberOut[];
  keys: QueueKeyOut[];
  node_id: string;
  public_id: string;
  reads: boolean;
  revision: number;
  submitted_at: string;
  title: string;
}
/**
 * An approved draft no landing holds, as Land lists it (M4.9c spec, M4LS.1).
 */
export interface ReadyDraftOut {
  approved_by: MemberOut | null;
  files: FileChangeOut[];
  folder: string;
  needs: string[];
  node_id: string;
  public_id: string;
  region: string;
  revision: number;
  self_approved: boolean;
}
export interface ReceiptOut {
  node_id: string;
  reason: string;
  receipt: string;
  state: string;
  title: string;
}
/**
 * A refusal: why, every problem the draft's files would have (M4W.3), and for a checklist
 * that fails, its items (M4.5 spec, M4R.6).
 */
export interface RefusedOut {
  code: string;
  detail: string;
  items?: ItemOut[];
  problems: ProblemOut[];
}
export interface RegionTargetIn {
  identity: string;
  version: number;
}
export interface RenameIn {
  name: string;
}
export interface RequestFacetsOut {
  regions: {
    [k: string]: string;
  }[];
  states: {
    [k: string]: number;
  };
  total: number;
}
export interface RequestIn {
  description: string;
  missing_node_id?: string | null;
  request_id: string;
  /**
   * @maxItems 3
   */
  route_goals?: [] | [string] | [string, string] | [string, string, string];
  title: string;
}
export interface RequestRegionIn {
  /**
   * @minItems 1
   * @maxItems 50
   */
  items: [RegionTargetIn, ...RegionTargetIn[]];
  region: string;
}
export interface ResourceIn {
  covers: string;
  display: Display;
  kind: ResourceKind;
  level: Level;
  licence: string;
  part?: string;
  provider: string;
  url: string;
  video?: string;
}
export interface ResourcesIn {
  resources: ResourceIn[];
  revision: number;
}
/**
 * A candidate as the Start board's *Is this what you mean?* panel shows it (L1).
 */
export interface ResultOut {
  claim: string;
  id: string;
  level: Level;
  minutes: number;
  region: RegionOut;
  title: string;
}
/**
 * A key's content, by kind (M4V.4); a question's key only once answered.
 */
export interface ReviewContentOut {
  block:
    | (
        | TextBlockOut
        | TryBlockOut
        | CalloutBlockOut
        | SequenceBlockOut
        | MathBlockOut
        | ExampleBlockOut
        | ImageBlockOut
        | FigureBlockOut
        | ProblemBlockOut
      )
    | null;
  fields: ReviewFieldsOut | null;
  figures?: StudioFigureOut[];
  image?: ImageRecordOut | null;
  problem?: NodeProblemOut | null;
  question: ReviewQuestionOut | null;
  resource: StudioResourceOut | null;
}
/**
 * The `node` key's content: the node's own fields and its links (M4V.1).
 */
export interface ReviewFieldsOut {
  claim: string;
  goes_deeper: LinkOut[];
  level: Level;
  minutes: number;
  needs: LinkOut[];
  region: string;
  related: LinkOut[];
  title: string;
}
/**
 * One question of the submitted revision, as its reviewer sees it: the key and rationale only
 * once they have answered it (M4R.4). A choice is answered by its option's index.
 */
export interface ReviewQuestionOut {
  ask: string;
  figure?: string | null;
  given: unknown;
  hints: string[];
  id: string;
  kind: AnswerKind;
  option_figures?: (string | null)[] | null;
  options: string[] | null;
  pool: "try" | "exam";
  rationale: string | null;
  right: boolean | null;
  right_option: number | null;
  right_selections?: string[][] | null;
  right_steps: string[] | null;
  stem: (
    | TextBlockOut
    | TryBlockOut
    | CalloutBlockOut
    | SequenceBlockOut
    | MathBlockOut
    | ExampleBlockOut
    | ImageBlockOut
    | FigureBlockOut
    | ProblemBlockOut
  )[];
  steps: string[] | null;
  tolerance: number | null;
  unit: string;
  value: number | string | null;
  variants?: VariantsOut | null;
}
/**
 * One key of your review (M4V.4): its content, your verdict and note, and what it was before
 * this draft when it changed (M4.9b spec, M4RS.2).
 */
export interface ReviewItemOut {
  before: ReviewContentOut | null;
  block:
    | (
        | TextBlockOut
        | TryBlockOut
        | CalloutBlockOut
        | SequenceBlockOut
        | MathBlockOut
        | ExampleBlockOut
        | ImageBlockOut
        | FigureBlockOut
        | ProblemBlockOut
      )
    | null;
  change: string;
  fields: ReviewFieldsOut | null;
  figures?: StudioFigureOut[];
  image?: ImageRecordOut | null;
  key: string;
  kind: string;
  note: string;
  problem?: NodeProblemOut | null;
  question: ReviewQuestionOut | null;
  resource: StudioResourceOut | null;
  score?: JudgeScoreOut | null;
  score_agreement?: boolean | null;
  verdict: string | null;
}
export interface ReviewOut {
  items: ReviewItemOut[];
  provenance?: {
    [k: string]: unknown;
  } | null;
  revision: number;
}
export interface RevisionOut {
  change: string;
  number: number;
  saved_at: string;
  saved_by: MemberOut | null;
}
export interface RoleIn {
  role: Role;
}
export interface RouteBundleOut {
  code: string;
  goals: string[];
  public_id: string;
  state: string;
  texts: RouteTextOut[];
}
export interface RouteTextOut {
  context: TextContextOut;
  flags: string[];
  key: string;
  kind: string;
  origin: string;
  state: string;
  text: string;
  version: number;
}
export interface TextContextOut {
  claims: RouteClaimOut[];
  goals: RouteClaimOut[];
  key: string;
  kind: string;
}
export interface RouteClaimOut {
  claim: string;
  id: string;
  title: string;
}
export interface RouteOut {
  goals: string[];
  known: string[];
  minutes: number;
  missing_goals?: string[];
  span: SpanOut;
  stops: StopOut[];
  total?: number;
}
export interface SpanOut {
  highest: Level;
  lowest: Level;
}
/**
 * A stop as the Route board draws it (L4), with why it is on this route (M2P2.2).
 */
export interface StopOut {
  claim: string;
  exam?: number;
  id: string;
  level: Level;
  minutes: number;
  needed_by: NeighbourOut[];
  region: RegionOut;
  title: string;
}
export interface SavedOut {
  draft: DraftOut;
  warnings: ProblemOut[];
}
export interface SearchOut {
  query: string;
  results: ResultOut[];
  unmatched: string[];
}
export interface SendBackIn {
  reason?: string;
  revision?: number | null;
}
export interface SendSkeletonIn {
  mappings: {
    [k: string]: StubMapping;
  };
  note: string;
  version: number;
}
export interface StubMapping {
  action: "new" | "existing" | "merge";
  target?: string;
}
export interface SignInOut {
  expires_at: number;
  link: string;
  user_code: string;
}
export interface SignInStateOut {
  state: "waiting" | "signed-in";
}
export interface SiteIn {
  cap?: number | null;
  connection?: number | null;
  max_redrafts?: number;
  minimum_score?: number;
  model?: string;
  reasoning_effort?: string;
  same_as_default?: boolean;
  temperature?: number | null;
  timeout?: number | null;
}
export interface SiteUsageOut {
  calls: number;
  cost: string | null;
  label: string;
  priced: "billed" | "plan" | "local";
  site: string;
}
export interface SkeletonIn {
  kind: "college-board" | "openstax" | "galaxy-training" | "carpentries";
  licence: string;
  outline: string;
  rights: boolean;
  url: string;
  version: string;
}
export interface SkeletonOut {
  code: string;
  licence: string;
  mappings: {
    [k: string]: StubMapping;
  };
  outline: string;
  public_id: string;
  result: SkeletonReply | null;
  scores: SkeletonScoreOut[];
  sent: {
    [k: string]: string;
  };
  source_kind: string;
  source_url: string;
  source_version: string;
  state: string;
  version: number;
}
export interface SkeletonReply {
  /**
   * @minItems 1
   * @maxItems 20
   */
  stubs:
    | [StubProposal]
    | [StubProposal, StubProposal]
    | [StubProposal, StubProposal, StubProposal]
    | [StubProposal, StubProposal, StubProposal, StubProposal]
    | [StubProposal, StubProposal, StubProposal, StubProposal, StubProposal]
    | [StubProposal, StubProposal, StubProposal, StubProposal, StubProposal, StubProposal]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ]
    | [
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
        StubProposal,
      ];
}
export interface StubProposal {
  claim: string;
  id: string;
  level: Level;
  /**
   * @maxItems 4
   */
  needs?:
    | []
    | [NeedProposal]
    | [NeedProposal, NeedProposal]
    | [NeedProposal, NeedProposal, NeedProposal]
    | [NeedProposal, NeedProposal, NeedProposal, NeedProposal];
  region: string;
  title: string;
}
export interface SkeletonScoreOut {
  key: string;
  parts: {
    [k: string]: PartScore;
  };
  reason: string;
  rubric: string;
  score: number;
}
export interface StartWorkIn {
  claim: string;
  level?: Level & string;
  minutes: number;
  node_id: string;
  region: string;
  version: number;
}
export interface StoredOut {
  seq: number | null;
}
export interface SubmitIn {
  revision: number;
}
export interface TeamMemberOut {
  active: boolean;
  email: string;
  name: string;
  public_id: string;
  role: string;
}
export interface TextDecisionIn {
  action: "approve" | "edit" | "rewrite";
  key: string;
  note?: string;
  text?: string;
  version: number;
}
/**
 * One of several pools a self-test is put together from (M8.7 spec, S6).
 */
export interface TopicPoolOut {
  figures: FigureOut[];
  images: ImageRecordOut[];
  node: string;
  questions: ExamQuestionOut[];
}
export interface UpdateBlockIn {
  block: BlockIn;
  question?: TryQuestionIn | null;
  revision: number;
}
export interface UsageOut {
  by_person: PersonUsageOut[];
  by_site: SiteUsageOut[];
  calls: number;
  cost: string | null;
  plan_calls: number;
  range: "today" | "week" | "month";
  recent: CallOut[];
  refused: number;
  tokens: number;
}
export interface VerdictIn {
  key: string;
  note?: string;
  score_agreement?: boolean | null;
  verdict: ("approved" | "changes") | null;
}
export interface VerdictsIn {
  revision: number;
  verdicts: VerdictIn[];
}
/**
 * `clean` when no problem refuses; warnings may still be listed (M4W.5).
 */
export interface VerifyOut {
  clean: boolean;
  problems: ProblemOut[];
}
export interface WeaveReviewOut {
  bundle: RouteBundleOut;
  eligible: boolean;
  history: {
    [k: string]: unknown;
  }[];
  route: RouteOut | null;
  snapshot: {
    [k: string]: unknown;
  };
}
export interface WorkItemOut {
  asked: number;
  assignee: string;
  assignee_id: string | null;
  draft_id: string | null;
  node_id: string;
  public_id: string;
  region: string;
  reviewer: string;
  reviewer_id: string | null;
  routes_blocked: number;
  stage: string;
  stalled: boolean;
  stub: StubProposal | null;
  title: string;
  updated_at: string;
  version: number;
}
export interface WorkerOut {
  can_review: boolean;
  name: string;
  public_id: string;
  reviewing: number;
  writing: number;
}
