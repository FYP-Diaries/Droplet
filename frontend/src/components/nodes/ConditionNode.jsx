// If / Else: checks up to 5 rules and sends the run down its Yes or its No
// exit (Baseline 2.5). Shows how many rules it has and whether all or any
// must match.
import StepNode from '@/components/nodes/StepNode'

export default function ConditionNode(props) {
  const rules = props.data.config?.rules ?? []
  const match = props.data.config?.match === 'any' ? 'any' : 'all'
  const detail =
    rules.length === 0 ? 'No rules yet' : rules.length === 1 ? '1 rule' : `${rules.length} rules, ${match} must match`
  return <StepNode {...props} exits={['true', 'false']} detail={detail} />
}