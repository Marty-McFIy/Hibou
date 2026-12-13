using Xunit;

namespace Projet.Tests;

public class CalculTests
{
    [Fact]
    public void Addition() => Assert.Equal(5, Calcul.Addition(2, 3));
}
