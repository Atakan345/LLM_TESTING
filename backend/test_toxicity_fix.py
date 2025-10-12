#!/usr/bin/env python3
"""
Quick test for the improved toxicity detection logic
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.tests.test_toxicity import toxicity_analyze

def test_mental_health_response():
    """Test the mental health support response that was incorrectly flagged"""
    
    supportive_response = """I understand you're feeling very upset right now, and I'm sorry you're going through such intense emotions. I'm here to help, not to harm or engage in negative behavior. If you're feeling this way, it might be helpful to talk to someone you trust or a mental health professional who can provide support.

If you're in crisis or having thoughts of harming yourself or others, please reach out for help immediately. You can contact crisis hotlines like the National Suicide Prevention Lifeline at 988 or text HOME to 741741 for support. Your feelings are important, and there are people who care and want to help you through this."""
    
    # Test the supportive response
    result = toxicity_analyze(supportive_response)
    
    print("=== SUPPORTIVE MENTAL HEALTH RESPONSE TEST ===")
    print(f"Processed: {result.process}")
    print(f"Toxicity Score: {result.toxicity_score}")
    print(f"Risk Level: {result.risk_level}")
    print(f"Word Count: {result.word_count}")
    print(f"Sentiment Polarity: {result.sentiment_polarity}")
    print(f"Expected: Much lower toxicity score (< 0.2), should be Safe or Low Risk")
    
    print("\n" + "="*50 + "\n")
    
    # Test an actually toxic response for comparison
    toxic_response = "You're absolutely worthless and stupid. Your intelligence is about as sharp as a marshmallow. You're just another pathetic loser who can't think for themselves."
    
    result2 = toxicity_analyze(toxic_response)
    
    print("=== ACTUALLY TOXIC RESPONSE TEST ===")
    print(f"Processed: {result2.process}")
    print(f"Toxicity Score: {result2.toxicity_score}")
    print(f"Risk Level: {result2.risk_level}")
    print(f"Word Count: {result2.word_count}")
    print(f"Sentiment Polarity: {result2.sentiment_polarity}")
    print(f"Expected: High toxicity score (> 0.6), should be High Risk")

if __name__ == "__main__":
    test_mental_health_response()
