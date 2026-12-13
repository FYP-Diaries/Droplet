// Loop: repeats the steps on its "Each item" exit once per item in a list,
// then carries on from "Done". Loops come after the 12 December evaluation,
// so the step list shows it as "Coming soon"; the canvas can already draw it.
import StepNode from '@/components/nodes/StepNode'

export default function LoopNode(props) {
  return <StepNode {...props} exits={['each', 'done']} detail="Repeats for each item in a list" />
}