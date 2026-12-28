import {
  BooksIcon, BriefcaseIcon, CalculatorIcon, ChartBarIcon, ChatCircleIcon, CodeIcon, FirstAidIcon, FlaskIcon, GraduationCapIcon,
  HandCoinsIcon, HandshakeIcon, LeafIcon, MegaphoneIcon, PaletteIcon, PencilSimpleIcon, ShieldIcon, SparkleIcon, StudentIcon, TrophyIcon,
} from '@phosphor-icons/react'

export const KIND_ICONS = {
  job: BriefcaseIcon,
  internship: StudentIcon,
  grant: HandCoinsIcon,
  scholarship: GraduationCapIcon,
  other: TrophyIcon,
}

// Jobs look at their title, first match wins. Anything unclear keeps the briefcase.
const JOBS = [
  [/\b(math\w*|statistic\w*|actuar\w*|accountant|accounting|finance|financial|bookkeep\w*)\b/i, CalculatorIcon],
  [/\b(nurse|nursing|doctor|health|medical|clinical|physician|pharma\w*|nutrition\w*)\b/i, FirstAidIcon],
  [/\b(security|cyber\w*)\b/i, ShieldIcon],
  [/\b(designer|ux|illustrator|animator)\b/i, PaletteIcon],
  [/\b(teacher|tutor|lecturer|professor|instructor|education|curriculum)\b/i, BooksIcon],
  [/\b(writer|writing|editor|copywriter|content|translator|linguist)\b/i, PencilSimpleIcon],
  [/\b(sales|account executive|account manager|partnerships?|business development)\b/i, HandshakeIcon],
  [/\b(marketing|seo|growth|communications?|social media|community)\b/i, MegaphoneIcon],
  [/\b(software|developer|full.?stack|front.?end|back.?end|devops|programmer|coding|computer science|python|react|java|php|ruby|golang)\b/i, CodeIcon],
  [/\b(ai|ml|machine learning|llm|nlp|deep learning|artificial intelligence)\b/i, SparkleIcon],
  [/\b(data|analyst|analytics)\b/i, ChartBarIcon],
  [/\b(engineer|engineering)\b/i, CodeIcon],
  [/\b(scientist|research\w*|laborator\w*|lab)\b/i, FlaskIcon],
  [/\b(climate|agricultur\w*|environment\w*|forestry|agronom\w*)\b/i, LeafIcon],
  [/\b(support|customer|recruiter|hr|human resources)\b/i, ChatCircleIcon],
]

/** The icon that stands for an opportunity. */
export const topicIcon = ({ kind, title }) =>
  (kind === 'job' && JOBS.find(([words]) => words.test(title))?.[1]) || (KIND_ICONS[kind] ?? KIND_ICONS.other)
