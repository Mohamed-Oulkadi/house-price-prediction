from rest_framework import serializers

FURNISHING_CHOICES = ["furnished", "semi-furnished", "unfurnished"]
YES_NO_CHOICES     = ["yes", "no"]


class HouseSerializer(serializers.Serializer):
    """Validates a full house document (features + price)."""
    area             = serializers.FloatField(min_value=0)
    bedrooms         = serializers.IntegerField(min_value=0)
    bathrooms        = serializers.IntegerField(min_value=0)
    stories          = serializers.IntegerField(min_value=0)
    parking          = serializers.IntegerField(min_value=0)
    mainroad         = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    guestroom        = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    basement         = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    hotwaterheating  = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    airconditioning  = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    prefarea         = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    furnishingstatus = serializers.ChoiceField(choices=FURNISHING_CHOICES, default="unfurnished")
    price            = serializers.FloatField(min_value=0)


class PredictSerializer(serializers.Serializer):
    """Validates a prediction request (no price field needed)."""
    area             = serializers.FloatField(min_value=0)
    bedrooms         = serializers.IntegerField(min_value=0)
    bathrooms        = serializers.IntegerField(min_value=0)
    stories          = serializers.IntegerField(min_value=0)
    parking          = serializers.IntegerField(min_value=0)
    mainroad         = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    guestroom        = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    basement         = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    hotwaterheating  = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    airconditioning  = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    prefarea         = serializers.ChoiceField(choices=YES_NO_CHOICES, default="no")
    furnishingstatus = serializers.ChoiceField(choices=FURNISHING_CHOICES, default="unfurnished")