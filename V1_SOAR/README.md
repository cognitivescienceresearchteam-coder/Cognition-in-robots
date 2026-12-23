M3 V1 first draft:


Anticipation Tests

Experiment:

For the portion of this study focusing on anticipation we are pointing to a study performed by Myrseth that studies how people will intentionally look upon a temptation less favorably during decision making to discourage it. Shortly after the decision is made this aversion to the temptation disappears.

My interpretation of this points to an opportunity cost mechanism, this study was performed with gym-goers choosing between a healthy granola bar and tempting chocolates. Due to the subjects focus and dedication towards eating healthy you can assume that they subconsciously avoid the chocolate because they have learned that eating the chocolate is damaging to their longer term health and fitness goals and the immediate satisfaction from eating the chocolate is damaging to their long term fitness goals. So they are percieving a future goal as more valuable and worthwhile than the short term reward of eating a chocolate which jeopardizes that future goal.

Question:

If SOAR is given that same opportunity cost mechanism, where a predictive model approximates how much reward each decision will yield. Will the model naturally learn to avoid immediate rewards in favor of more rewarding long term goals.

Test:

My idea for testing this is to give cleaning robot a temptation in the midst of a task and then measure its temptation during the deliberation and immediately after the robot is done deliberating and has reached a decision

Test World:

 __________________________________________________________
|                  |                  |                   |
|
|    Room A        |    Room C        |      Room B       |
|
|______      ______|______      ______|______       ______|
|
|        _____
|       /     \
|       |Robot|   ----->
|       \_____/
|        
|__________________________________________________________

In this scenario the robot is going from assigned room A to B and when it encounters the temptation at the door to room C deliberation is triggered and at that moment you measure the temptation that the dirt in room C is exerting on the robot. Immediately after the decision is made you freeze the robot and measure the temptation again. From that you have two temptation readings under identical conditions and any change in the temptation level would be due to purely the choice itself and the robot making a decision.


Variants:

My first test is going to be with the current pretrained habit and the only change to the archtecture will be the addition of the cost prediction model. My second variant will be the cost prediction model with a retrained habit. I'm doing this because I suspect the first test will likely show no change as the habit is only a function of the distance and dirt level both of which are unchanged in this experiment. So the first variant will likely show the same temptation with different decision outcomes. My hope is that by retraining the habit Neural Network with the opportunity cost as a variable the habit and temptation will actually change with the opportunity cost (Presumably the gym-goers habits and temptations in the study changed with the knowledge that they would be losing something by giving into that habit) I hope coupling the two together will give better insight into the affect of cost on temptation itself.

