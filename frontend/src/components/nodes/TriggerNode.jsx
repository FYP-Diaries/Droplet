// The trigger: where every run starts. It is always the first step, so
// nothing can wire into it, and a workflow has exactly one (Baseline 2.4).
// For 12 December the only trigger is "When you press Run".
import StepNode from '@/components/nodes/StepNode'

export default function TriggerNode(props) {
  const manual = (props.data.action_name ?? 'manual') === 'manual'
  return <StepNode {...props} hasInput={false} exits={['main']} detail={manual ? 'Starts when you press Run' : null} />
}