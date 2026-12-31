// Generated from apps/api/openapi.json by `npm run api-types`. Do not edit (M0 part 7 spec, P7.2).
export type AccessKind = "added" | "link" | "role" | "deactivated" | "reactivated" | "removed";
/**
 * T10.1's five. A level describes a node, never a learner.
 */
export type Level = "first-steps" | "foundations" | "introductory" | "intermediate" | "advanced";
export type CalloutKind = "misconception" | "caveat" | "convention";
export type AnswerKind = "choice" | "number" | "sequence" | "order" | "figure";
export type Display = "embed" | "link";
export type ResourceKind = "video" | "reading" | "tutorial" | "exercise";
/**
 * A draft's state; each label is the one word Studio says it in (states spec, S4).
 */
export type DraftState = "open" | "submitted" | "approved" | "landed" | "discarded";
/**
 * What one decision did: a move of the request's table (`requests/_moves.py`).
 */
export type RequestAction =
  | "accept"
  | "decline"
  | "merge"
  | "snooze"
  | "resume"
  | "region"
  | "assign"
  | "assign_review"
  | "start";
/**
 * A request's state; each label is the word its queue's tab says (S4).
 */
export type RequestState =
  "requested" | "snoozed" | "accepted" | "implementing" | "merged" | "declined";
/**
 * What a learner asked for: a goal, or a node a route names and lacks.
 */
export type RequestType = "goal" | "node";
export type LinkKind = "needs" | "goes-deeper" | "related";
export type Given = "approved" | "changes";
export type LandingState = "pending" | "refused" | "open" | "failed" | "merged" | "closed";
export type PersonState = "active" | "no-password" | "not-verified" | "deactivated";
/**
 * In rank order: each role includes the ones before it.
 */
export type Role = "author" | "reviewer" | "operator";
/**
 * Where on a route a text stands: before it, at a stop, or between two.
 */
export type TextKind = "introduction" | "why" | "bridge";
/**
 * Who wrote the current text: the model, or a person through an edit (#500).
 */
export type TextOrigin = "model" | "person";
export type TextState = "pending" | "ready" | "rewriting" | "approved";
/**
 * Where an outline may come from (S18), in the order Studio offers them.
 */
export type SkeletonSource = "openstax" | "college-board" | "galaxy-training" | "carpentries";
/**
 * What one review event did: a logging move of the text's table (`tracks/_moves.py`).
 */
export type TextAction = "edit" | "approve" | "self-approve" | "rewrite" | "rewritten";

export interface ApiSchemas {
  AISettingsOut: AISettingsOut;
  AcceptProposalIn: AcceptProposalIn;
  AccessChangeOut: AccessChangeOut;
  AccessChangesOut: AccessChangesOut;
  AccessKind: AccessKind;
  AccountOut: AccountOut;
  AddExamQuestion: AddExamQuestion;
  AddFigure: AddFigure;
  AddImage: AddImage;
  AnswerIn: AnswerIn;
  AnswerKind: AnswerKind;
  AnswerOut: AnswerOut;
  AppliedProposalOut: AppliedProposalOut;
  ApproveIn: ApproveIn;
  AssignWorkIn: AssignWorkIn;
  AssignmentIn: AssignmentIn;
  AssistantActionOut: AssistantActionOut;
  AssistantSessionCreateIn: AssistantSessionCreateIn;
  AssistantSessionListOut: AssistantSessionListOut;
  AssistantSessionOut: AssistantSessionOut;
  AssistantTurnIn: AssistantTurnIn;
  AssistantTurnOut: AssistantTurnOut;
  BatchIn: BatchIn;
  Binding: Binding;
  BuildOut: BuildOut;
  BulkIn: BulkIn;
  CallOut: CallOut;
  CalloutBlock: CalloutBlock;
  CalloutKind: CalloutKind;
  CheckOut: CheckOut;
  CheckedOut: CheckedOut;
  ChecklistOut: ChecklistOut;
  ChoiceAnswer: ChoiceAnswer;
  ChoiceOut: ChoiceOut;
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
  DeleteBlock: DeleteBlock;
  DeleteExamQuestion: DeleteExamQuestion;
  Display: Display;
  DraftNodeOut: DraftNodeOut;
  DraftOut: DraftOut;
  DraftState: DraftState;
  DraftSummaryOut: DraftSummaryOut;
  EarlierOut: EarlierOut;
  EditIn: EditIn;
  EvaluationOut: EvaluationOut;
  EvaluationPartOut: EvaluationPartOut;
  EvaluationScoreOut: EvaluationScoreOut;
  EventOut: EventOut;
  ExamPoolOut: ExamPoolOut;
  ExamQuestion: ExamQuestion;
  ExampleBlock: ExampleBlock;
  ExploreOut: ExploreOut;
  ExploreTopicOut: ExploreTopicOut;
  FigureAnswer: FigureAnswer;
  FigureAssociationIn: FigureAssociationIn;
  FigureBlock: FigureBlock;
  FigureKitOut: FigureKitOut;
  FigureOut: FigureOut;
  FigureSource: FigureSource;
  FigureTaskOut: FigureTaskOut;
  FileChangeOut: FileChangeOut;
  FilesOut: FilesOut;
  GitHubIn: GitHubIn;
  GitHubOut: GitHubOut;
  GitHubProblemOut: GitHubProblemOut;
  Given: Given;
  GivenIn: GivenIn;
  GoalSuggestIn: GoalSuggestIn;
  GroupIn: GroupIn;
  GroupOut: GroupOut;
  HealthOut: HealthOut;
  ImageBlock: ImageBlock;
  ImageRecord: ImageRecord;
  InFilesOut: InFilesOut;
  IndexOut: IndexOut;
  InsertBlock: InsertBlock;
  ItemOut: ItemOut;
  JudgePartOut: JudgePartOut;
  JudgeScoreOut: JudgeScoreOut;
  KitMistakeOut: KitMistakeOut;
  LandingEntryOut: LandingEntryOut;
  LandingIn: LandingIn;
  LandingOut: LandingOut;
  LandingState: LandingState;
  LastLinkOut: LastLinkOut;
  LearnerProblemOut: LearnerProblemOut;
  Level: Level;
  Link: Link;
  LinkKind: LinkKind;
  LinkTargetOut: LinkTargetOut;
  MadeAppIn: MadeAppIn;
  MappedMistakeOut: MappedMistakeOut;
  MathBlock: MathBlock;
  MeOut: MeOut;
  MemberOut: MemberOut;
  Message: Message;
  MoveBlock: MoveBlock;
  NamedTrackOut: NamedTrackOut;
  NeedProposal: NeedProposal;
  NeighbourOut: NeighbourOut;
  NewAppIn: NewAppIn;
  NewAppOut: NewAppOut;
  NewNodeIn: NewNodeIn;
  NodeOut: NodeOut;
  NodeProblemOut: NodeProblemOut;
  Notice: Notice;
  NumberAnswer: NumberAnswer;
  OpenIn: OpenIn;
  Option: Option;
  OptionOut: OptionOut;
  OrderAnswer: OrderAnswer;
  PageOut: PageOut;
  PartScore: PartScore;
  PasswordLinkOut: PasswordLinkOut;
  PeopleOut: PeopleOut;
  PersonIn: PersonIn;
  PersonOut: PersonOut;
  PersonState: PersonState;
  PersonUsageOut: PersonUsageOut;
  ProblemBlock: ProblemBlock;
  ProblemKitOut: ProblemKitOut;
  ProblemOut: ProblemOut;
  ProposalOut: ProposalOut;
  Provenance: Provenance;
  ProviderOut: ProviderOut;
  PublishTrackIn: PublishTrackIn;
  QuestionChecksOut: QuestionChecksOut;
  QuestionKitOut: QuestionKitOut;
  QueueKeyOut: QueueKeyOut;
  QueuedDraftOut: QueuedDraftOut;
  ReadyDraftOut: ReadyDraftOut;
  Receipt: Receipt;
  ReceiptOut: ReceiptOut;
  Region: Region;
  RegionChoiceOut: RegionChoiceOut;
  RegionTargetIn: RegionTargetIn;
  RemoveFigure: RemoveFigure;
  RemoveImage: RemoveImage;
  RemoveProblem: RemoveProblem;
  RenameIn: RenameIn;
  RequestAction: RequestAction;
  RequestFacetsOut: RequestFacetsOut;
  RequestIn: RequestIn;
  RequestOut: RequestOut;
  RequestRegionIn: RequestRegionIn;
  RequestState: RequestState;
  RequestType: RequestType;
  RequestsOut: RequestsOut;
  Resource: Resource;
  ResourceKind: ResourceKind;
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
  SequenceAnswer: SequenceAnswer;
  SequenceBlock: SequenceBlock;
  SetFields: SetFields;
  SetFigure: SetFigure;
  SetImageRecord: SetImageRecord;
  SetLinks: SetLinks;
  SetProblem: SetProblem;
  SetResources: SetResources;
  SettingsOut: SettingsOut;
  SideCardOut: SideCardOut;
  SignInOut: SignInOut;
  SignInStateOut: SignInStateOut;
  SiteFactsOut: SiteFactsOut;
  SiteIn: SiteIn;
  SiteOut: SiteOut;
  SiteUsageOut: SiteUsageOut;
  SkeletonIn: SkeletonIn;
  SkeletonOut: SkeletonOut;
  SkeletonReply: SkeletonReply;
  SkeletonScoreOut: SkeletonScoreOut;
  SkeletonSource: SkeletonSource;
  Source: Source;
  SourceIn: SourceIn;
  SpanOut: SpanOut;
  StartWorkIn: StartWorkIn;
  Step: Step;
  StopOut: StopOut;
  StoredOut: StoredOut;
  StubMapping: StubMapping;
  StubProposal: StubProposal;
  StudioFigureOut: StudioFigureOut;
  SubmitIn: SubmitIn;
  TextAction: TextAction;
  TextBlock: TextBlock;
  TextContextOut: TextContextOut;
  TextDecisionIn: TextDecisionIn;
  TextKind: TextKind;
  TextOrigin: TextOrigin;
  TextState: TextState;
  TopicPoolOut: TopicPoolOut;
  TriedOut: TriedOut;
  TryBlock: TryBlock;
  TryQuestion: TryQuestion;
  UpdateBlock: UpdateBlock;
  UpdateExamQuestion: UpdateExamQuestion;
  UsageOut: UsageOut;
  Varied: Varied;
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
}
export interface AcceptProposalIn {
  based_on: number;
  resolutions?: {
    [k: string]: unknown;
  };
}
export interface AccessChangeOut {
  at: string;
  by: string | null;
  id: number;
  kind: AccessKind;
  role_from: string;
  role_to: string;
  who: string;
}
export interface AccessChangesOut {
  changes: AccessChangeOut[];
  more: boolean;
}
export interface AccountOut {
  created_at: string;
  email: string;
  last_link: LastLinkOut | null;
  methods: string[];
  name: string;
  role: string;
}
export interface LastLinkOut {
  at: string;
  by: string;
}
export interface AddExamQuestion {
  kind: "add-exam-question";
  question: ExamQuestion;
}
/**
 * A question asked in a self-test (T7.1). `level` is None when it is the node's own.
 */
export interface ExamQuestion {
  answer: ChoiceAnswer | NumberAnswer | SequenceAnswer | OrderAnswer | FigureAnswer | Varied;
  claim?: string;
  id: string;
  level?: Level | null;
  rationale: string;
  stem: (
    | TextBlock
    | TryBlock
    | CalloutBlock
    | SequenceBlock
    | MathBlock
    | ExampleBlock
    | ImageBlock
    | FigureBlock
    | ProblemBlock
  )[];
  title: string;
}
/**
 * Answered by picking one of its options; exactly one is right.
 */
export interface ChoiceAnswer {
  kind: "choice";
  options: Option[];
}
export interface Option {
  figure?: string | null;
  misconception?: string;
  plain?: boolean;
  right?: boolean;
  text: string;
}
/**
 * Answered with a value, right within its tolerance; none means exactly.
 */
export interface NumberAnswer {
  kind: "number";
  tolerance?: number | null;
  unit?: string;
  value: number;
}
/**
 * Answered by typing: case and spaces ignored unless `exact`; any accepted form is right.
 */
export interface SequenceAnswer {
  accept?: string[];
  exact?: boolean;
  kind: "sequence";
  value: string;
}
/**
 * Answered by putting the steps in order; written in the right one (M4.8c spec, M4Q.3).
 */
export interface OrderAnswer {
  kind: "order";
  steps: string[];
}
/**
 * Answered by working its figure (M6.6b spec, M6FA.3): right when the k-mers picked, in
 * order, are one of `accept`, which the figure's component computes and the folder's read fills.
 * In a try `figure` is the question's own; in the exam pool, the one figure its stem places.
 */
export interface FigureAnswer {
  accept?: string[][];
  figure: string;
  kind: "figure";
}
/**
 * An exam question whose values and answer a kit draws from a seed (M8.6 spec, V1). It takes
 * an answer's place until `draw` gives the question its own, of the kind it `answers`.
 */
export interface Varied {
  answers: string;
  kind: "varied";
  kit: string;
  params: {
    [k: string]: unknown;
  };
}
/**
 * Markdown: everything between the directives.
 */
export interface TextBlock {
  kind: "text";
  markdown: string;
}
/**
 * Where a try question sits; the question itself is in node.yaml.
 */
export interface TryBlock {
  kind: "try";
  question: string;
}
/**
 * A boxed note, written by its own kind: `:::{misconception} TPM is not a count`.
 */
export interface CalloutBlock {
  callout: CalloutKind;
  kind: "callout";
  markdown: string;
  title: string;
}
/**
 * DNA, RNA or protein letters, drawn in groups of ten (M4.8c spec, M4Q.2).
 */
export interface SequenceBlock {
  kind: "sequence";
  letters: string;
}
/**
 * A display formula in TeX, drawn by KaTeX (M6.2 spec, M6MX.1).
 */
export interface MathBlock {
  kind: "math";
  tex: string;
}
/**
 * A worked example, read step by step, never run (M6MX.2).
 */
export interface ExampleBlock {
  kind: "example";
  markdown: string;
  title: string;
}
/**
 * An image from the node's images/ folder (M6.3 spec, M6IM.1).
 */
export interface ImageBlock {
  caption: string;
  file: string;
  kind: "image";
}
/**
 * A figure from the node's figures/ folder, by its stem (M6.4 spec, M6FG.1).
 */
export interface FigureBlock {
  caption: string;
  file: string;
  kind: "figure";
}
/**
 * Where the node's problem sits (M6.7 spec, M6PR.3); the problem is problem.yaml.
 */
export interface ProblemBlock {
  kind: "problem";
}
/**
 * A new figure and its block at `at`: the file's whole text (the composer, M6CO.2), or a
 * component's starter data with its alt text. Its stem is free, after its component.
 *
 * Made for a `question` instead (M6.6b spec, M6FA.7), it is placed by no block: it answers that
 * question, as a try's figure or as the one figure in an exam question's stem.
 */
export interface AddFigure {
  alt?: string | null;
  at?: number | null;
  caption?: string;
  component?: string | null;
  kind: "add-figure";
  question?: string | null;
  text?: string | null;
}
/**
 * An image's record and its block at `at`, one save (M6IM.4); its file comes with the save.
 */
export interface AddImage {
  at: number;
  caption: string;
  kind: "add-image";
  record: ImageRecord;
}
export interface ImageRecord {
  alt: string;
  author: string;
  file: string;
  licence: string;
  source: string | null;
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
  approved?: string[];
  blocks: (
    | TextBlock
    | TryBlock
    | CalloutBlock
    | SequenceBlock
    | MathBlock
    | ExampleBlock
    | ImageBlock
    | FigureBlock
    | ProblemBlock
  )[];
  claim: string;
  exam: ExamQuestion[];
  figures?: StudioFigureOut[];
  goes_deeper: Link[];
  images?: ImageRecord[];
  level: Level;
  minutes: number;
  needs: Link[];
  problem?: NodeProblemOut | null;
  provenance?: Provenance | null;
  questions: TryQuestion[];
  region: string;
  related: Link[];
  resources: Resource[];
  title: string;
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
  source: FigureSource | null;
  stem: string;
  text: string;
}
/**
 * Where a figure's data came from, when it came from elsewhere; drawn as *Data: <title>*.
 */
export interface FigureSource {
  title: string;
  url?: string | null;
}
export interface Link {
  node: string;
  reason: string;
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
 * What provenance.json holds: public receipts, and the items each is bound to. Items are keyed
 * by their typed ref, which the file and the API write as `block/3`.
 */
export interface Provenance {
  items: {
    [k: string]: Binding;
  };
  receipts: {
    [k: string]: Receipt;
  };
  version?: number;
}
/**
 * An item's receipts, bound to the item as it is by its fingerprint.
 */
export interface Binding {
  baseline?: string | null;
  fingerprint: string;
  receipts: string[];
}
/**
 * Which model wrote an item, by which prompt and settings, from which sources.
 */
export interface Receipt {
  model: string;
  prompt_id: string;
  settings: {
    [k: string]: number | string | null;
  };
  sources: Source[];
}
/**
 * A source a model was given, by its hash; what is public of it, when it is.
 */
export interface Source {
  hash: string;
  licence?: string | null;
  title?: string | null;
  url?: string | null;
}
/**
 * A question asked inside the prose, with hints. Exam questions are not these (M4E.2).
 */
export interface TryQuestion {
  answer: ChoiceAnswer | NumberAnswer | SequenceAnswer | OrderAnswer | FigureAnswer;
  ask: string;
  figure?: string | null;
  hints: string[];
  id: string;
  rationale: string;
}
export interface Resource {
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
  proposal_state:
    ("queued" | "running" | "ready" | "refused" | "failed" | "accepted" | "discarded") | null;
  target: string;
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
  state: "queued" | "running" | "ready" | "refused" | "failed";
  user_text: string;
}
export interface AssistantTurnIn {
  request_id: string;
  text: string;
}
export interface BatchIn {
  account: string;
  entries: unknown[];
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
  action: RequestAction;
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
 * A dry run's answer (part 8 spec, K5): whether the save would store the edit, the problems
 * that would refuse it, its warnings, and what the composer and the problem tab draw: the edit's
 * figure as far as it reads, with what it derives, and the node's problem with its sample.
 */
export interface CheckedOut {
  figure?: StudioFigureOut | null;
  problem?: NodeProblemOut | null;
  problems: ProblemOut[];
  saves: boolean;
  warnings: ProblemOut[];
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
/**
 * One of the checklist's rules, and whether it passes.
 */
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
export interface ChoiceOut {
  label: string;
  value: string;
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
  grouping_state: "pending" | "running" | "ready" | "unavailable";
  merged_node_id: string;
  merged_request: string | null;
  proposal: {
    [k: string]: unknown;
  };
  public_id: string;
  region: string;
  request_type: RequestType;
  snoozed_until: string | null;
  state: RequestState;
  submission_notes: string[];
  suggestions: {
    [k: string]: unknown;
  }[];
  title: string;
  updated_at: string;
  version: number;
}
export interface DecisionOut {
  action: RequestAction;
  actor: string;
  created_at: string;
  reason: string;
  version: number;
}
export interface EarlierOut {
  public_id: string;
  reason: string;
  state: RequestState;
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
/**
 * The block at `at` removed; a `try` block takes its question with it. The problem's block
 * goes only with its problem (`RemoveProblem`), never alone (M6PR.6).
 */
export interface DeleteBlock {
  at: number;
  kind: "delete-block";
}
export interface DeleteExamQuestion {
  kind: "delete-exam-question";
  question_id: string;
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
export interface EditIn {
  dry_run?: boolean;
  edit:
    | SetFields
    | SetLinks
    | SetResources
    | SetImageRecord
    | RemoveImage
    | AddFigure
    | SetFigure
    | RemoveFigure
    | SetProblem
    | RemoveProblem
    | InsertBlock
    | AddImage
    | DeleteBlock
    | UpdateBlock
    | MoveBlock
    | AddExamQuestion
    | UpdateExamQuestion
    | DeleteExamQuestion;
  proposal?: FigureAssociationIn | null;
  revision: number;
}
/**
 * The given fields changed, the rest kept.
 */
export interface SetFields {
  claim?: string | null;
  kind: "set-fields";
  level?: Level | null;
  minutes?: number | null;
  region?: string | null;
  title?: string | null;
}
/**
 * One kind of link replaced whole: the lists are short, and CS0111 reads across kinds.
 */
export interface SetLinks {
  kind: "set-links";
  link_kind: LinkKind;
  links: Link[];
}
export interface SetResources {
  kind: "set-resources";
  resources: Resource[];
}
/**
 * An image's record added, or replaced where its file is already recorded (M6IM.1).
 */
export interface SetImageRecord {
  kind: "set-image-record";
  record: ImageRecord;
}
/**
 * An image gone whole: its record and every block that places it, on the page and in each
 * exam stem (M6IM.3, #356). Its file goes with its record, in the save.
 */
export interface RemoveImage {
  file: string;
  kind: "remove-image";
}
/**
 * A figure's file replaced by `text`, kept as written; refused unless it validates.
 */
export interface SetFigure {
  kind: "set-figure";
  stem: string;
  text: string;
}
/**
 * A figure gone whole: its file, every block that places it on the page and in each exam
 * stem, and every try question's `figure` naming it (M6FG.5; #356's lesson).
 */
export interface RemoveFigure {
  kind: "remove-figure";
  stem: string;
}
/**
 * The node's problem replaced by `text`, kept as written; its block added at the body's end
 * when it has none. Refused unless the file validates against this node's callouts.
 */
export interface SetProblem {
  kind: "set-problem";
  text: string;
}
/**
 * The node's problem gone whole: its file and its block.
 */
export interface RemoveProblem {
  kind: "remove-problem";
}
/**
 * `block` at position `at`; a `try` block brings its question in with it.
 */
export interface InsertBlock {
  at: number;
  block:
    | TextBlock
    | TryBlock
    | CalloutBlock
    | SequenceBlock
    | MathBlock
    | ExampleBlock
    | ImageBlock
    | FigureBlock
    | ProblemBlock;
  kind: "insert-block";
  question?: TryQuestion | null;
}
/**
 * The block at `at` replaced in place. A `try` block's question is edited through it: a try
 * replacing a try replaces its question where it is listed; a try replacing another block brings
 * its question in; another block replacing a try takes the old question out.
 */
export interface UpdateBlock {
  at: number;
  block:
    | TextBlock
    | TryBlock
    | CalloutBlock
    | SequenceBlock
    | MathBlock
    | ExampleBlock
    | ImageBlock
    | FigureBlock
    | ProblemBlock;
  kind: "update-block";
  question?: TryQuestion | null;
}
/**
 * The block at `at` moved to position `to`. The questions list stays as it is: node.yaml's
 * order is the author's, and the body's markers say where each is asked (#173).
 */
export interface MoveBlock {
  at: number;
  kind: "move-block";
  to: number;
}
export interface UpdateExamQuestion {
  kind: "update-exam-question";
  question: ExamQuestion;
  question_id: string;
}
export interface FigureAssociationIn {
  copy_digest: string;
  proposal_id: string;
  resolutions?: {
    [k: string]: unknown;
  };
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
 * A node's exam pool, its answers included: exam answers are not a secret in v1, so the
 * browser grades (M4E.6, M8.3 P5). With the figures and images its stems and options place.
 */
export interface ExamPoolOut {
  figures: FigureOut[];
  images: ImageRecord[];
  level: Level;
  questions: ExamQuestion[];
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
  source: FigureSource | null;
  stem: string;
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
  region: Region;
  title: string;
}
export interface Region {
  id: string;
  name: string;
}
export interface NamedTrackOut {
  bundle_id: string;
  goals: string[];
  name: string;
  public_id: string;
}
/**
 * A figure kit as the composer offers it (part 8 spec, K5): its data's schema, a starter and
 * what the starter derives, for Choose's drawing, and what a learner may do with its figures.
 */
export interface FigureKitOut {
  data_schema: {
    [k: string]: unknown;
  };
  derived: {
    [k: string]: unknown;
  };
  name: string;
  starter: {
    [k: string]: unknown;
  };
  tasks: FigureTaskOut[];
}
/**
 * A task a learner may do with a kit's figures (M6FA.2), and its fields' schema.
 */
export interface FigureTaskOut {
  fields_schema: {
    [k: string]: unknown;
  };
  name: string;
}
export interface FileChangeOut {
  change: string;
  file: string;
}
/**
 * A revision's text files by their path in its folder, exactly as they would land.
 */
export interface FilesOut {
  number: number;
  texts: {
    [k: string]: string;
  };
}
export interface GitHubIn {
  app_id: string;
  key: string;
  repository: string;
}
/**
 * The App, never its key: only the fingerprint GitHub lists it by.
 */
export interface GitHubOut {
  app_id?: string | null;
  checked_at?: string | null;
  fingerprint?: string | null;
  locked: boolean;
  name?: string | null;
  page?: string | null;
  problems: GitHubProblemOut[];
  repository: string;
  status: "off" | "waiting" | "on";
}
export interface GitHubProblemOut {
  fix: string;
  link: string;
  says: string;
  stops: boolean;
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
/**
 * Every value of a group. A secret that is left out stays as it is.
 */
export interface GroupIn {
  values: {
    [k: string]: string | null;
  };
}
export interface GroupOut {
  help: string;
  key: string;
  locked: string | null;
  note: string | null;
  options: OptionOut[];
  title: string;
  tries: string | null;
}
export interface OptionOut {
  choices: ChoiceOut[];
  has_secret: boolean;
  help: string;
  key: string;
  kind: "text" | "pick" | "secret";
  label: string;
  value: string | null;
}
export interface HealthOut {
  ai?: "configured" | "not configured";
  checks: CheckOut[];
  status: "ok" | "down";
}
/**
 * What only a file can change, shown so that nobody looks for it in vain.
 */
export interface InFilesOut {
  label: string;
  value: string;
  variable: string;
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
  connected: boolean;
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
/**
 * A node a link may name: a landed node, or a live draft of a new one (M6.1 spec, M6LD.4).
 */
export interface LinkTargetOut {
  draft: boolean;
  id: string;
  title: string;
}
export interface MadeAppIn {
  code: string;
  state: string;
}
export interface MeOut {
  evidence?: string | null;
  site: SiteFactsOut;
  user: MemberOut | null;
}
/**
 * What a page must know about its site (self-hosting part 5, A5).
 */
export interface SiteFactsOut {
  authoring: boolean;
  mail: boolean;
  run_by: string | null;
  sign_up: boolean;
}
/**
 * Every error answer: the sentence a person reads and its diagnostic code (spec M4D.4), then
 * the problems a save's files would have (M4W.3) and the checklist's items (M4R.6), if any.
 */
export interface Message {
  code: string;
  detail: string;
  items?: ItemOut[];
  problems?: ProblemOut[];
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
export interface NewAppIn {
  repository: string;
}
/**
 * What the browser posts to GitHub to make the App.
 */
export interface NewAppOut {
  action: string;
  manifest: string;
}
/**
 * A new node's first fields.
 */
export interface NewNodeIn {
  claim: string;
  level: Level;
  minutes: number;
  region: string;
  title: string;
}
export interface NodeOut {
  blocks: (
    | TextBlock
    | TryBlock
    | CalloutBlock
    | SequenceBlock
    | MathBlock
    | ExampleBlock
    | ImageBlock
    | FigureBlock
    | ProblemBlock
  )[];
  claim: string;
  figures?: FigureOut[];
  folder: string;
  goes_deeper: SideCardOut[];
  id: string;
  images?: ImageRecord[];
  level: Level;
  minutes: number;
  needed_by: SideCardOut[];
  needs: SideCardOut[];
  problem?: LearnerProblemOut | null;
  provenance?: Provenance | null;
  providers: ProviderOut[];
  questions: TryQuestion[];
  region: Region;
  related: SideCardOut[];
  resources: Resource[];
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
 * The name a page shows for a resource's provider.
 */
export interface ProviderOut {
  id: string;
  name: string;
}
export interface Notice {
  link?: string | null;
  says: string;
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
  evidence: string;
  more: boolean;
  seen: number;
}
export interface PartScore {
  reason: string;
  score: number;
}
/**
 * The password link, shown this once. `mailed` is null on a site that sends no mail.
 */
export interface PasswordLinkOut {
  link: string;
  mailed: boolean | null;
  person: PersonOut;
}
export interface PersonOut {
  email: string;
  name: string;
  public_id: string;
  role: string;
  state: PersonState;
}
export interface PeopleOut {
  learners: number;
  more: boolean;
  people: PersonOut[];
  team: number;
}
export interface PersonIn {
  email: string;
  name?: string;
  role?: Role | "";
}
export interface PersonUsageOut {
  calls: number;
  name: string;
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
  state:
    | "requested"
    | "snoozed"
    | "accepted"
    | "merged"
    | "declined"
    | "implementing"
    | "drafted"
    | "approved"
    | "live"
    | "discarded";
  title: string;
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
/**
 * A candidate as the Start board's *Is this what you mean?* panel shows it (L1).
 */
export interface ResultOut {
  claim: string;
  id: string;
  level: Level;
  minutes: number;
  region: Region;
  title: string;
}
/**
 * A key's content, by kind (M4V.4); a question's key only once answered.
 */
export interface ReviewContentOut {
  block:
    | TextBlock
    | TryBlock
    | CalloutBlock
    | SequenceBlock
    | MathBlock
    | ExampleBlock
    | ImageBlock
    | FigureBlock
    | ProblemBlock
    | null;
  fields: ReviewFieldsOut | null;
  figures?: StudioFigureOut[];
  image?: ImageRecord | null;
  problem?: NodeProblemOut | null;
  question: ReviewQuestionOut | null;
  resource: Resource | null;
}
/**
 * The `node` key's content: the node's own fields and its links (M4V.1).
 */
export interface ReviewFieldsOut {
  claim: string;
  goes_deeper: Link[];
  level: Level;
  minutes: number;
  needs: Link[];
  region: string;
  related: Link[];
  title: string;
}
/**
 * One question of the submitted revision, as its reviewer sees it: the question whole (the
 * content classes, N1.4), its answer `hidden()` and its rationale and claim held back until they
 * have answered it (M4R.4; part 2 of the second audit, K3). A choice is answered by its option's
 * index.
 */
export interface ReviewQuestionOut {
  given: unknown;
  id: string;
  pool: "try" | "exam";
  question: TryQuestion | ExamQuestion;
  right: boolean | null;
  shown: boolean;
  variants?: Varied | null;
}
/**
 * One key of your review (M4V.4): its content, your verdict and note, and what it was before
 * this draft when it changed (M4.9b spec, M4RS.2).
 */
export interface ReviewItemOut {
  before: ReviewContentOut | null;
  block:
    | TextBlock
    | TryBlock
    | CalloutBlock
    | SequenceBlock
    | MathBlock
    | ExampleBlock
    | ImageBlock
    | FigureBlock
    | ProblemBlock
    | null;
  change: string;
  fields: ReviewFieldsOut | null;
  figures?: StudioFigureOut[];
  image?: ImageRecord | null;
  key: string;
  kind: string;
  note: string;
  problem?: NodeProblemOut | null;
  question: ReviewQuestionOut | null;
  resource: Resource | null;
  score?: JudgeScoreOut | null;
  score_agreement?: boolean | null;
  verdict: string | null;
}
export interface ReviewOut {
  items: ReviewItemOut[];
  provenance?: Provenance | null;
  revision: number;
}
export interface RevisionOut {
  change: string;
  number: number;
  saved_at: string;
  saved_by: MemberOut | null;
}
export interface RoleIn {
  role: Role | "";
}
export interface RouteBundleOut {
  code: string;
  goals: string[];
  public_id: string;
  state: ("queued" | "running" | "ready" | "refused" | "failed") | "flagged";
  texts: RouteTextOut[];
}
export interface RouteTextOut {
  context: TextContextOut;
  flags: string[];
  key: string;
  kind: TextKind;
  origin: TextOrigin;
  state: TextState | "flagged";
  text: string;
  version: number;
}
export interface TextContextOut {
  claims: RouteClaimOut[];
  goals: RouteClaimOut[];
  key: string;
  kind: TextKind;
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
  region: Region;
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
export interface SettingsOut {
  files: InFilesOut[];
  groups: GroupOut[];
  steps: Step[];
}
export interface Step {
  done: boolean;
  link?: string | null;
  needed?: boolean;
  says: string;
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
  kind: SkeletonSource;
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
  state: "queued" | "running" | "ready" | "refused" | "failed";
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
  evidence: string;
}
export interface SubmitIn {
  revision: number;
}
export interface TextDecisionIn {
  action: TextAction;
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
  images: ImageRecord[];
  level: Level;
  node: string;
  questions: ExamQuestion[];
}
export interface TriedOut {
  says: string;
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
  verdict: Given | null;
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
  stage: "accepted" | "writing" | "waiting for review" | "approved" | "live" | "discarded";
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
