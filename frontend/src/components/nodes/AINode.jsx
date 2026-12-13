// AI agent: asks the AI model to read or write text, and passes its answer to
// later steps. AI steps come after the 12 December evaluation, so the step
// list shows it as "Coming soon"; the canvas can already draw it.
import StepNode from '@/components/nodes/StepNode'

export default function AINode(props) {
  return <StepNode {...props} exits={['main']} detail="Writes or reads text with AI" />
}