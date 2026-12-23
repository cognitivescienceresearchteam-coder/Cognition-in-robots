# M3 opportunity cost experiment

Extract these files inside the existing M3_native_soar folder, alongside run_episode.py. Use the Python environment you use for M3 (NumPy and soar-sml 9.6.5). The included JSON contains trained weights. To fit them again and compare episodes, run

    python opportunity_cost.py --seeds 40 --test-seeds 10 --horizon 24
    python run_opportunity_cost.py --mode observe --seed 5001
    python run_opportunity_cost.py --mode apply --seed 5001

Each run writes opportunity_hHORIZON_MODE_SEED.csv. For paired experiments repeat both modes with the same list of fresh seeds. Summarize by episode, since doorway observations within one run are correlated.

## What the estimate means

At each visible-dirt corridor snapshot on the A-to-B route, training forks the grid world twice. Each branch executes its candidate for up to one decision interval (three steps by default), then pursues assigned work. The target is assigned dirt cleaned over the same 24-step budget. This deliberately values mission progress. The signed difference Q(next_room) minus Q(detour) estimates assigned dirt forgone by detouring. The horizon, continuation policy, and unit of reward define this estimate. It is specific to this map and reward definition. The linear ridge predictor uses position, visible temptation, temptation distance, remaining assigned dirt and battery from the existing Python percept. For a cross-architecture comparison expose the same input precision to both models.

## Native decision and measurements

Observe logs predictions while stock Soar makes the choice. Apply replaces the stock next_room and detour evaluation productions in memory for this runner. At the first eligible decision of each episode their scores are tanh(gap) and -tanh(gap) respectively. This is an explicit design choice that makes a positive predicted loss favor continuing. For a tied prediction (absolute gap at most 1e-9), or outside the probe it uses the archived M3 scores 0.8 and -1.0. If you have customized those two productions, reconcile the runner with those changes before using apply. Both runs disable chunking and freeze native habit learning. Use observe as the matched baseline for this experiment.

The CSV logs perceptual dirt strength, estimated outcomes, the supplied detour evaluation score and actual decision. An evaluation score can be available even on a cycle where Soar acts habitually. Use deliberated and level to interpret it. Rows correspond to distinct decision points. To test an immediate post-choice rebound you would need a separate same-snapshot probe of an internal signal capable of changing with commitment. The predictor here gives identical estimates for identical features.

The doorway experiment measures one choice per A-to-B trip. Later decisions in the same episode use ordinary M3 control. Both modes record the first eligible decision only. Save distinct trained models with --out during training and --model when running.
